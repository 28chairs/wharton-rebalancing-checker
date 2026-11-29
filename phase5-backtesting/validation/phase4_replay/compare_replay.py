#!/usr/bin/env python3
"""Independent diff of Jimmy's Phase 4 historical replay vs the research engine (1996-01..2026-09).

Inputs (frozen copies, inputs/phase4_replay/): the replay JSONL log (+ its CSV export) and Phase 1 snapshots/latest/monthly.csv.
Research side: research_snapshot (byte copy of backtest/*.py), same data layer.
Nothing from checker/recommend is imported: prices, NAV, states and metrics are rebuilt here.
Writes results/phase4_replay/: summary.json, triggers.csv, targets.csv, run_dates.csv, trade_sizes.csv, nav.csv, decomposition.csv
"""
import os, sys, json, math, hashlib
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
from harness import research_env

IN = os.path.join(H, "inputs", "phase4_replay"); OUT = os.path.join(H, "results", "phase4_replay"); os.makedirs(OUT, exist_ok=True)
UNIVERSE = ["SPMO", "QUAL", "SGOV", "MSFT", "AVGO", "TSM", "ANET", "ADBE", "NWSA", "ADSK", "SHOP", "FIG", "SCHL", "DUOL"]
IPS = {"SPMO": .35, "QUAL": .40, "SGOV": .05, "MSFT": .03, "AVGO": .025, "TSM": .025, "ANET": .02, "ADBE": .025, "NWSA": .015,
       "ADSK": .015, "SHOP": .015, "FIG": .01, "SCHL": .01, "DUOL": .01}
GROWTH = [t for t in UNIVERSE if t not in ("SPMO", "QUAL", "SGOV")]
SLEEVE = {"SPMO": "MOM", "QUAL": "QUAL", "SGOV": "CASH", **{t: "GRO" for t in GROWTH}}
START, END = "1996-01", "2026-09"; V0 = 150000.0

data, engine, configs = research_env.load()
df = data.build_long(); sig = data.signals(df)
months = pd.period_range(START, END, freq="M"); m0 = months[0] - 1
allm = pd.period_range(m0, END, freq="M")

# ---------- replay log
L = [json.loads(l) for l in open(os.path.join(IN, "decision_log_replay_1996_2026.jsonl"))]
runs = [x for x in L if x["event"] == "recommendation"]
R = {pd.Period(x["replay"]["month"], "M"): x for x in runs}

# ---------- independent price book: Phase 1 adj_close, back-extended with the research sleeve return series
mon = pd.read_csv(os.path.join(IN, "phase1_monthly.csv")); mon = mon[mon.ticker.isin(UNIVERSE) & mon.adj_close.notna()]
px = pd.DataFrame(index=allm, columns=UNIVERSE, dtype=float); proxy_months = {}
for t in UNIVERSE:
    s = mon[mon.ticker == t].set_index("month").adj_close; s.index = pd.PeriodIndex(s.index, freq="M")
    s = s[(s.index >= allm[0]) & (s.index <= allm[-1])]
    px.loc[s.index, t] = s.values
    first = s.index.min(); lvl = s.loc[first]; m = first; n = 0
    while m - 1 >= allm[0]:
        lvl = lvl / (1 + df.loc[m, SLEEVE[t]]); m = m - 1; px.loc[m, t] = lvl; n += 1
    proxy_months[t] = (str(allm[0]), str(first - 1)) if n else None
ret_t = px.pct_change().loc[months]          # per-ticker monthly returns used by the replay

# ---------- 1. rebuild the replay NAV from its own trades
pos = {t: math.floor(IPS[t] * V0 / px.loc[m0, t]) for t in UNIVERSE}; cash = V0 - sum(pos[t] * px.loc[m0, t] for t in UNIVERSE)
nav, nav_chk, trade_rows, w_after = {}, [], [], {}
for m in months:
    v = cash + sum(pos[t] * px.loc[m, t] for t in UNIVERSE); nav[m] = v
    if m in R:
        x = R[m]; nav_chk.append(dict(month=str(m), logged=x["section_b_value"], rebuilt=v, diff=v - x["section_b_value"]))
        for tr in x["trades"]:
            trade_rows.append(dict(month=str(m), ticker=tr["ticker"], side=tr["side"], shares=tr["shares"], amount=tr["amount"],
                                   price_logged=tr["price"], price_rebuilt=px.loc[m, tr["ticker"]], kind=tr["kind"], nav=v))
            pos[tr["ticker"]] = float(tr["target_shares"])
        cash = x["residual_cash"]
    tot = cash + sum(pos[t] * px.loc[m, t] for t in UNIVERSE)
    w_after[m] = {t: pos[t] * px.loc[m, t] / tot for t in UNIVERSE}
nav = pd.Series(nav); nav_chk = pd.DataFrame(nav_chk); trades = pd.DataFrame(trade_rows)
# month-end value AFTER the month's return = value before next month's... we use value at month-end (before trades, no costs: same)
rp = pd.concat([pd.Series({m0: V0}), nav]); rep_ret = rp.pct_change().loc[months]

def met(r):
    m = engine.metrics(r, df["RF"]); return {k: float(v) for k, v in m.items()}
def mdd_info(r):
    w = (1 + r).cumprod(); pk = w.cummax(); dd = w / pk - 1; t = dd.idxmin(); p = w.loc[:t].idxmax()
    return float(dd.min()), str(p), str(t)

# ---------- research reference runs (1996-01 start, engine.run, costs 5 bps)
opt = configs.opt()
rr = engine.run(df, sig, opt, START, END, return_path=True)
rb = engine.run(df, sig, engine.default_cfg(), START, END)

# ---------- 2. trigger states by type (research single-trigger runs; triggers are independent state machines)
def states(which, col, test):
    w = engine.run(df, sig, configs.opt(which), START, END, return_path=True)["w"]; return test(w[col])
rs = {"T1": states("t1", "CASH", lambda s: s > 0.05 + 1e-9), "T2": states("t2", "MOM", lambda s: s < 0.35 - 1e-9),
      "T4": states("t4", "GRO", lambda s: s < 0.20 - 1e-9)}
def flips(s): 
    s = s.astype(bool); prev = s.shift(1, fill_value=False); return [f"{p} {'on' if v else 'off'}" for p, v in s[s != prev].items()]
rep_state = {t: {} for t in ("T1", "T2", "T4")}; cur = {t: False for t in rep_state}; chg = []
evaluated = {}
for m in months:
    if m in R:
        for s in R[m]["triggers"]:
            if s["id"] in cur:
                if s["status"] == "fired": cur[s["id"]] = True; chg.append((str(m), s["id"], "on"))
                if s["status"] == "released": cur[s["id"]] = False; chg.append((str(m), s["id"], "off"))
                if s["id"] == "T1" and s.get("active") is not None: pass
    for t in cur: rep_state[t][m] = cur[t]
trig_rows = []; trig_ok = {}
for t in ("T1", "T2", "T4"):
    a = flips(pd.Series(rep_state[t])); b = flips(rs[t]); trig_ok[t] = a == b
    trig_rows.append(dict(trigger=t, replay=" ".join(a).replace(" on", ":on").replace(" off", ":off"),
                          research=" ".join(b).replace(" on", ":on").replace(" off", ":off"), identical=a == b, n_changes=len(a)))
# T1 tier (35% vs 50%) check: research CASH target vs replay SGOV target at runs (covered by targets check)

# ---------- 3. targets at every run vs research combined targets that month
tw = rr["w"]; trow = []
for m, x in R.items():
    t = x["target_weights"]; g = sum(t.get(k, 0) for k in GROWTH)
    rep = np.array([t["SPMO"], t["QUAL"], g, t["SGOV"]]); res = tw.loc[m].values
    # per-name split of the growth sleeve should be IPS-proportional
    split = max(abs(t.get(k, 0) / g - IPS[k] / 0.2) for k in GROWTH) if g else 0.0
    trow.append(dict(month=str(m), rep_SPMO=rep[0], rep_QUAL=rep[1], rep_GROWTH=rep[2], rep_SGOV=rep[3], res_MOM=res[0], res_QUAL=res[1],
                     res_GRO=res[2], res_CASH=res[3], max_abs_diff=float(np.abs(rep - res).max()), growth_split_dev=split))
targets = pd.DataFrame(trow)

# ---------- 4. run (trade) dates: research rebalance months = quarter-end or state change (no change counted in month 0)
st = pd.DataFrame({t: rs[t] for t in rs}); tier = engine.run(df, sig, configs.opt("t1"), START, END, return_path=True)["w"]["CASH"].round(4)
key = st.astype(int).astype(str).agg("".join, axis=1) + "|" + tier.astype(str)
res_runs = [m for i, m in enumerate(months) if m.month in (3, 6, 9, 12) or (i > 0 and key.iloc[i] != key.iloc[i - 1])]
rep_runs = sorted(R)
run_dates = pd.DataFrame(dict(month=[str(m) for m in sorted(set(res_runs) | set(rep_runs))]))
run_dates["research"] = run_dates.month.isin([str(m) for m in res_runs]); run_dates["replay"] = run_dates.month.isin([str(m) for m in rep_runs])

# ---------- 5. trade sizes: research per-sleeve trade |new - drifted| / V at each research rebalance vs replay amounts by sleeve / NAV
def research_trades(cost):
    d = df.loc[START:END]; Rm = d[["MOM", "QUAL", "GRO", "CASH"]].values; h = engine.BASE.copy() if hasattr(engine, "BASE") else np.array([.35, .4, .2, .05])
    out = {}
    w = tw.values
    for i, m in enumerate(months):
        h = h * (1 + Rm[i]); V = h.sum()
        if m in res_runs:
            new = V * w[i]; out[m] = (new - h) / V; trn = np.abs(new - h).sum(); h = new - cost * trn * w[i]
    return out
rt = research_trades(0.0005)
tr = trades.copy(); tr["sleeve"] = tr.ticker.map(lambda t: {"SPMO": "MOM", "QUAL": "QUAL", "SGOV": "CASH"}.get(t, "GRO"))
tr["signed"] = np.where(tr.side == "BUY", 1, -1) * tr.amount / tr.nav
rep_tr = tr.groupby(["month", "sleeve"]).signed.sum().unstack(fill_value=0.0).reindex(columns=["MOM", "QUAL", "GRO", "CASH"], fill_value=0.0)
srow = []
for m in sorted(set(rt) & set(pd.PeriodIndex(rep_tr.index, freq="M"))):
    a = rep_tr.loc[str(m)].values; b = rt[m]
    srow.append(dict(month=str(m), **{f"rep_{k}": v for k, v in zip(["MOM", "QUAL", "GRO", "CASH"], a)},
                     **{f"res_{k}": v for k, v in zip(["MOM", "QUAL", "GRO", "CASH"], b)},
                     rep_turnover=np.abs(a).sum() / 2, res_turnover=np.abs(b).sum() / 2, max_abs_diff=float(np.abs(a - b).max())))
sizes = pd.DataFrame(srow)

# ---------- 6. decomposition ladder (fractional simulator, same run months and targets)
RES_SLEEVE = df.loc[START:END, ["MOM", "QUAL", "GRO", "CASH"]]
def sim(ret_by_ticker, cost=0.0, run_months=rep_runs, tgt=None):
    """Fractional, ticker-level; at run months rebalance every ticker to the target weight; between runs drift."""
    cols = list(ret_by_ticker.columns); h = np.array([IPS.get(c, 0) for c in cols]) * 1.0
    if tgt is None: tgt = {m: R[m]["target_weights"] for m in run_months}
    vals = []
    for m in months:
        h = h * (1 + ret_by_ticker.loc[m].values); V = h.sum(); vals.append(V)
        if m in tgt:
            w = np.array([tgt[m].get(c, 0) for c in cols]); new = V * w; trn = np.abs(new - h).sum(); h = new - cost * trn * w
    v = pd.Series(vals, index=months); return pd.concat([pd.Series({m0: 1.0}), v]).pct_change().loc[months]
# sleeve-level returns expressed per ticker (every growth name gets GRO) -> lets one simulator do every rung
def tickers_from(sleeve_ret, override=None):
    o = pd.DataFrame({t: sleeve_ret[SLEEVE[t]] for t in UNIVERSE}, index=months)
    if override is not None:
        for t in override.columns: o[t] = override[t]
    return o
res_tgt = {m: {"SPMO": tw.loc[m, "MOM"], "QUAL": tw.loc[m, "QUAL"], "SGOV": tw.loc[m, "CASH"],
               **{t: tw.loc[m, "GRO"] * IPS[t] / 0.2 for t in GROWTH}} for m in res_runs}
ladder = []
def add(name, r, note):
    m = met(r); d = mdd_info(r); ladder.append(dict(step=name, CAGR=m["CAGR"], Sharpe=m["Sharpe"], MaxDD=m["MaxDD"], peak=d[1], trough=d[2], note=note))
add("L0 research engine (5 bps costs)", rr["rets"], "engine.run opt(), 1996-01")
add("L0b harness sim, research targets+dates, 5 bps", sim(tickers_from(RES_SLEEVE), 0.0005, res_runs, res_tgt), "should equal L0")
add("L1 no costs", sim(tickers_from(RES_SLEEVE), 0.0, res_runs, res_tgt), "costs removed")
add("L2 replay run dates + targets", sim(tickers_from(RES_SLEEVE)), "replay's 151 run months and logged targets, research sleeve returns")
core = ret_t[["SPMO", "QUAL", "SGOV"]]
add("L3 + replay SPMO/QUAL/SGOV price series", sim(tickers_from(RES_SLEEVE, core)), "Phase 1 adj_close (vs research spliced series)")
add("L4 + single growth names (vs QQQ/BusEq)", sim(ret_t[UNIVERSE]), "all 14 tickers at replay prices, fractional")
add("L5 replay as logged (whole shares, $100 min, SGOV sweep)", rep_ret, "NAV rebuilt from the replay's own trades")
# alternative order: single names alone on top of L1
add("A1 L1 + single growth names only", sim(tickers_from(RES_SLEEVE, ret_t[GROWTH]), 0.0, res_runs, res_tgt), "order check")
add("A2 L1 + SPMO/QUAL/SGOV series only", sim(tickers_from(RES_SLEEVE, core), 0.0, res_runs, res_tgt), "order check")
lad = pd.DataFrame(ladder)

# ---------- outputs
rm, bm, pm = met(rr["rets"]), met(rb["rets"]), met(rep_ret)
summary = dict(
    inputs={f: hashlib.sha256(open(os.path.join(IN, f), "rb").read()).hexdigest()[:12] for f in sorted(os.listdir(IN))},
    runs=len(runs), csv_rows=int(len(pd.read_csv(os.path.join(IN, "decision_log.csv")))), trade_rows_jsonl=len(trades),
    nav_rebuild_max_abs_diff_usd=float(nav_chk["diff"].abs().max()), trade_price_max_rel_diff=float(((trades.price_logged - trades.price_rebuilt).abs() / trades.price_rebuilt).max()),
    triggers_identical=trig_ok, targets_max_abs_diff=float(targets.max_abs_diff.max()), growth_split_max_dev=float(targets.growth_split_dev.max()),
    run_dates=dict(research=len(res_runs), replay=len(rep_runs), only_research=run_dates[run_dates.research & ~run_dates.replay].month.tolist(),
                   only_replay=run_dates[~run_dates.research & run_dates.replay].month.tolist()),
    trade_size=dict(n=len(sizes), max_abs_diff_pct_nav=float(sizes.max_abs_diff.max()), median_abs_diff_pct_nav=float(sizes.max_abs_diff.median()),
                    mean_turnover_replay=float(sizes.rep_turnover.mean()), mean_turnover_research=float(sizes.res_turnover.mean())),
    metrics=dict(replay=pm, research_optimized=rm, research_baseline=bm),
    maxdd=dict(replay=mdd_info(rep_ret), research=mdd_info(rr["rets"])),
    final_value=dict(replay=float(nav.iloc[-1] * (1 + 0)), research=float(V0 * (1 + rr["rets"]).prod())),
    proxy_months={k: v for k, v in proxy_months.items()})
json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=1, default=str)
pd.DataFrame(trig_rows).to_csv(os.path.join(OUT, "triggers.csv"), index=False); targets.to_csv(os.path.join(OUT, "targets.csv"), index=False)
run_dates.to_csv(os.path.join(OUT, "run_dates.csv"), index=False); sizes.to_csv(os.path.join(OUT, "trade_sizes.csv"), index=False)
nv = pd.DataFrame({"replay_nav": nav, "replay_ret": rep_ret, "research_ret": rr["rets"].loc[months], "replay_sgov_w_after": pd.Series({m: w_after[m]["SGOV"] for m in months})}); nv.index = nv.index.astype(str); nv.to_csv(os.path.join(OUT, "nav.csv"))
lad.to_csv(os.path.join(OUT, "decomposition.csv"), index=False); nav_chk.to_csv(os.path.join(OUT, "nav_check.csv"), index=False)
pd.set_option("display.width", 250); print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, indent=1, default=str)); print(lad.round(5).to_string())
