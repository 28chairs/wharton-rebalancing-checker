#!/usr/bin/env python3
"""Phase 6 report integration for the Section B rebalancing checker.

One command regenerates every report artifact:

    /workspace/venv/bin/python /workspace/wharton/report/tools/generate_report.py \
        [--phase4 DIR] [--phase5 DIR] [--out /workspace/wharton/report]

Input resolution, per file (see INPUT_SCHEMA.md):
  1. Phase 4 / Phase 5 output directory, if given and the file exists.
  2. Otherwise the research backtest in /workspace/wharton/backtest/ (read-only).
Every output says which source it came from. Numbers are never invented:
anything without a source is written as a [PENDING PHASE n] placeholder.
"""
import argparse, datetime as dt, html, json, os, re, sys
import numpy as np, pandas as pd

ROOT = "/workspace/wharton"
RESEARCH = f"{ROOT}/backtest"
# Phase 1 signals (checker/DATA_FORMATS.md v1.1). Research signals are only a fallback when these are missing.
CHECKER_STORE = f"{ROOT}/checker/store"
CHECKER_MONTHLY = f"{ROOT}/checker/snapshots/latest/monthly.csv"
T4_D12_LOG_MIN = float(np.log(1.25))   # PRD "relative multiple up > 25% in 12 months" in LOG terms = 0.2231
T4_Z_MIN = 2.0
P4 = "[PENDING PHASE 4]"
P5 = "[PENDING PHASE 5]"

BASE_CFG = "Baseline (quarterly rebalance only)"
ORIG_CFG = "Combined original (T1+T2+T4)"
OPT_CFG = "Combined optimized (T1+T2+T4)"
CFG_ALIASES = {"baseline": BASE_CFG, "original": ORIG_CFG, "optimized": OPT_CFG}
WCOLS = ["w_SPMO", "w_QUAL", "w_GROWTH", "w_SGOV"]

# Report lead window (Claire, Nov 29, 2026): Jan 1996–Sep 2026.
# 1965–2026 and 2015+ remain available as appendix / --start --end views.
HEADLINE_START, HEADLINE_END = "1996-01", "2026-09"
FULL_START, FULL_END = "1965-07", "2026-09"
ETF_START, ETF_END = "2015-11", "2026-09"
APPENDIX_NOTE = "Research engine, reference window, not checker-validated"
LEAD_NOTE = "Lead window: checker-validated (Phase 5)"
REPLAY_NAV = f"{ROOT}/validation/results/phase4_replay/nav.csv"   # Phase 5 replay NAV + month-end SGOV weight
APPENDIX_WINDOWS = (
    ("full_1965-2026", FULL_START, FULL_END),
    ("etf_2015-2026", ETF_START, ETF_END),
)

# ----------------------------------------------------------------- helpers
def pct(x, d=1, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)): return "n/a"
    s = f"{x*100:+.{d}f}%" if sign else f"{x*100:.{d}f}%"
    return s.replace("-", "−")
def num(x, d=2):
    if x is None or (isinstance(x, float) and np.isnan(x)): return "n/a"
    return f"{x:.{d}f}".replace("-", "−")
def usdk(x): return f"${x/1000:,.1f}k"

def md_table(df):
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join("" if pd.isna(v) else str(v).replace("|", "\\|") for v in r.values) + " |")
    return "\n".join(out)

CSS = """<style>body{font-family:Helvetica,Arial,sans-serif;max-width:1100px;margin:24px auto;color:#222;font-size:14px}
table{border-collapse:collapse;margin:10px 0 22px;font-size:12.5px}th,td{border:1px solid #ccc;padding:4px 8px;text-align:left;vertical-align:top}
th{background:#f1f3f6}tr:nth-child(even) td{background:#fafafa}code{background:#f4f4f4;padding:1px 4px}
.pending{background:#fff3cd;padding:0 3px;font-weight:bold}h1{font-size:22px}h2{font-size:17px;margin-top:22px}h3{font-size:15px}</style>"""

def hl_pending(s):
    for p in (P4, P5): s = s.replace(html.escape(p), f'<span class="pending">{html.escape(p)}</span>')
    return s

def md_to_html(md, title):
    """Tiny Markdown subset (headings, tables, bullets, paragraphs, bold, code) -> HTML."""
    import re
    def inline(t):
        t = html.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
        return hl_pending(t)
    lines = md.splitlines(); out = []; i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split(" | ")]); i += 1
            out.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>")
            for r in rows[2:]: out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("</table>"); continue
        if l.startswith("```"):
            i += 1; buf = []
            while i < len(lines) and not lines[i].startswith("```"): buf.append(html.escape(lines[i])); i += 1
            out.append("<pre>" + "\n".join(buf) + "</pre>"); i += 1; continue
        m = re.match(r"^(#{1,4}) (.*)", l)
        if m: out.append(f"<h{len(m.group(1))}>{inline(m.group(2))}</h{len(m.group(1))}>")
        elif l.startswith("- "):
            out.append("<ul>")
            while i < len(lines) and lines[i].startswith("- "): out.append(f"<li>{inline(lines[i][2:])}</li>"); i += 1
            out.append("</ul>"); continue
        elif l.startswith("> "): out.append(f"<blockquote>{inline(l[2:])}</blockquote>")
        elif l.strip(): out.append(f"<p>{inline(l)}</p>")
        i += 1
    return f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>{CSS}</head><body>" + "\n".join(out) + "</body></html>"

class Sources:
    """Resolve each logical input to a Phase 4/5 file or the research fallback, and record provenance."""
    def __init__(self, p4, p5):
        self.p4, self.p5, self.log = p4, p5, []
    def get(self, key, phase, fname, fallback=None, required_cols=()):
        d = self.p4 if phase == 4 else self.p5
        path = os.path.join(d, fname) if d else None
        if path and os.path.exists(path):
            df = pd.read_csv(path); src = f"phase{phase}"
        elif fallback and os.path.exists(fallback):
            df = pd.read_csv(fallback); path = fallback; src = "research-fallback"
        else:
            self.log.append(dict(input=key, source="missing", path=path or "", rows=0, modified="")); return None, "missing"
        miss = [c for c in required_cols if c not in df.columns]
        if miss: raise SystemExit(f"[schema] {path} is missing required columns {miss}. See INPUT_SCHEMA.md")
        self.log.append(dict(input=key, source=src, path=path, rows=len(df),
                             modified=dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")))
        return df, src

# ------------------------------------------------- research engine (read-only)
_ENGINE = None
def engine():
    """Import the research backtest code without modifying it. Returns (df, sig, run, metrics, default_cfg, orig, opt)."""
    global _ENGINE
    if _ENGINE is None:
        sys.path.insert(0, RESEARCH); cwd = os.getcwd(); os.chdir(RESEARCH)
        try:
            import data as D, engine as E, configs as C
        finally:
            os.chdir(cwd)
        df = D.build_long(); sig = D.signals(df)
        _ENGINE = (df, sig, E.run, E.metrics, E.default_cfg, C.orig, C.opt)
    return _ENGINE

def research_timeseries(start, end):
    df, sig, run, metrics, default_cfg, orig, opt = engine()
    rows = []
    for alias, cfg in [("baseline", default_cfg()), ("original", orig()), ("optimized", opt())]:
        r = run(df, sig, cfg, start, end, return_path=True)
        w = r["w"]; val = (1 + r["rets"]).cumprod()
        t = pd.DataFrame({"date": val.index.astype(str), "config": CFG_ALIASES[alias], "value": val.values,
                          "w_SPMO": w["MOM"].values, "w_QUAL": w["QUAL"].values,
                          "w_GROWTH": w["GRO"].values, "w_SGOV": w["CASH"].values})
        rows.append(t)
    return pd.concat(rows, ignore_index=True)

def research_period_metrics(start, end, period_name=None):
    """Run the research engine on [start, end] and return a results_main-shaped frame.

    Numbers are always computed here, never typed in.
    """
    df, sig, run, metrics_fn, default_cfg, orig, opt = engine()
    if period_name is None:
        period_name = f"HEADLINE {start}..{end}"
    cfgs = {
        "Baseline (quarterly rebalance only)": default_cfg(),
        "T1 original (deploy SGOV, scaled 10-15%)": orig("t1"),
        "T1 optimized (defensive tiers + SMA re-entry)": opt("t1"),
        "T2 original (3 mo, shift 17.5 pts, exit on reversal)": orig("t2"),
        "T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold)": opt("t2"),
        "T4 original (z>2, trim 50%, exit z<1)": orig("t4"),
        "T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5)": opt("t4"),
        "Combined original (T1+T2+T4)": orig(),
        "Combined optimized (T1+T2+T4)": opt(),
    }
    rows = []
    for cn, c in cfgs.items():
        r = run(df, sig, c, start, end)
        m = metrics_fn(r["rets"], df["RF"])
        rows.append(dict(config=cn, period=period_name, **m,
                         turnover=r["turnover"], trig_events=r["events"]))
    return pd.DataFrame(rows)

def research_decision_log(start, end):
    """Trigger state-change log derived from the research engine's target-weight path (optimized set).
    Not the Phase 4 checker log: no trade sizes in shares, no human approvals."""
    df, sig, run, metrics, default_cfg, orig, opt = engine()
    r = run(df, sig, opt(), start, end, return_path=True)
    w = r["w"]; vals = r["vals"]; eq = 1 - w["CASH"]
    st = pd.DataFrame({"T1_tier": np.select([w["CASH"] > 0.49, w["CASH"] > 0.34], [2, 1], 0),
                       "T4_on": (w["GRO"] / eq) < (0.20 / 0.95) - 1e-6,
                       "T2_on": (w["MOM"] / eq) < (0.35 / 0.95) - 1e-6}, index=w.index)
    prev = st.shift(1); rows = []
    for i, p in enumerate(st.index):
        if i == 0: continue
        ch = []
        for c, lbl in [("T1_tier", "T1"), ("T4_on", "T4"), ("T2_on", "T2")]:
            if st[c].iloc[i] != prev[c].iloc[i]: ch.append((lbl, prev[c].iloc[i], st[c].iloc[i]))
        if not ch: continue
        s = sig.loc[p]
        reasons = []
        for lbl, a, b in ch:
            if lbl == "T1":
                if b > a: reasons.append(f"T1 defend tier {int(b)}: S&P {pct(s['DD'])} below 252-day high -> SGOV {pct(w['CASH'].iloc[i],0)}")
                else: reasons.append(f"T1 redeploy: S&P {s['SPX']:.0f} closed above 10-mo MA {s['SMA10']:.0f}")
            elif lbl == "T4":
                reasons.append(f"T4 {'trim growth 20%->10%' if b else 'restore growth'}: tech rel. P/B z = {num(s['RELPB_Z'])}, 12-mo change {num(s['RELPB_D12'])} (log)")
            else:
                reasons.append("T2 shift 10 pts SPMO->QUAL (3 months trailing S&P, cum. shortfall >= 1.5%)" if b else "T2 6-month hold ended -> back to target")
        prior = w.iloc[i - 1]; now = w.iloc[i]
        rows.append(dict(run_date=str(p), data_timestamp=f"{p} month-end close", source="research-engine-derived",
            growth_of_1=round(float((1 + r["rets"].loc[:p]).prod()), 4),
            triggers_changed=";".join(l for l, _, _ in ch),
            t1_sp500_dd=round(float(s["DD"]), 4), t1_sp500_close=round(float(s["SPX"]), 2), t1_sma10=round(float(s["SMA10"]), 2),
            t2_spmo_minus_spx_month=round(float(s["X"]), 4), t4_relpb_z=round(float(s["RELPB_Z"]), 3) if pd.notna(s["RELPB_Z"]) else None,
            t4_relpb_d12=round(float(s["RELPB_D12"]), 3) if pd.notna(s["RELPB_D12"]) else None,
            from_w_SPMO=round(prior["MOM"], 4), to_w_SPMO=round(now["MOM"], 4), from_w_QUAL=round(prior["QUAL"], 4), to_w_QUAL=round(now["QUAL"], 4),
            from_w_GROWTH=round(prior["GRO"], 4), to_w_GROWTH=round(now["GRO"], 4), from_w_SGOV=round(prior["CASH"], 4), to_w_SGOV=round(now["CASH"], 4),
            reason=" | ".join(reasons), approval_status=P4, approved_by=P4, executed=P4))
    return pd.DataFrame(rows)

# --------------------------------------------------------------- exports
def write_table(df, base, title, outdir, xlsx_sheets):
    df.to_csv(os.path.join(outdir, base + ".csv"), index=False)
    with open(os.path.join(outdir, base + ".md"), "w") as f: f.write(f"# {title}\n\n{md_table(df)}\n")
    with open(os.path.join(outdir, base + ".html"), "w") as f:
        f.write(f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>{CSS}</head><body><h1>{html.escape(title)}</h1>"
                + hl_pending(df.to_html(index=False, na_rep="", border=0, escape=True)) + "</body></html>")
    xlsx_sheets[base[:31]] = df

def fmt_metrics(m):
    f = m.copy()
    for c in ["CAGR", "Vol", "MaxDD"]: f[c] = f[c].map(lambda v: pct(v))
    for c in ["Sharpe", "Sortino", "Calmar", "turnover"]:
        if c in f: f[c] = f[c].map(lambda v: num(v))
    return f.rename(columns={"turnover": "Turnover/yr", "trig_events": "Events", "MaxDD": "Max DD"})

# ---------------------------------------------------------------- charts
def make_charts(ts, outdir, oos_start="2000-01", note=""):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ts = ts.copy(); ts["t"] = pd.PeriodIndex(ts["date"], freq="M").to_timestamp()
    colors = {BASE_CFG: "gray", ORIG_CFG: "tab:orange", OPT_CFG: "tab:blue"}
    labels = {BASE_CFG: "Baseline (quarterly rebalance)", ORIG_CFG: "Original triggers", OPT_CFG: "Optimized triggers"}
    span = f"{ts['date'].min()} to {ts['date'].max()}" + (f"\n{note}" if note else "")
    oos = pd.Period(oos_start, "M").to_timestamp(); paths = {}
    def oosline(ax):
        if ts["t"].min() < oos < ts["t"].max():
            ax.axvline(oos, ls="--", color="k", lw=0.8)
            ax.text(oos, 0.98, "  out-of-sample →", transform=ax.get_xaxis_transform(), va="top", fontsize=8)
    # growth
    fig, ax = plt.subplots(figsize=(11, 5.2))
    for cfg, g in ts.groupby("config", sort=False):
        ax.plot(g["t"], g["value"], label=labels.get(cfg, cfg), color=colors.get(cfg),
                lw=1.6 if cfg == OPT_CFG else 1.0, ls="--" if cfg == BASE_CFG else "-", zorder=3 if cfg == BASE_CFG else 2)
    ax.set_yscale("log"); ax.set_ylabel("Growth of $1 (log)"); ax.legend(); ax.grid(alpha=.3); oosline(ax)
    ax.set_title(f"Section B proxy: growth of $1, {span}"); fig.tight_layout()
    paths["growth"] = os.path.join(outdir, "growth.png"); fig.savefig(paths["growth"], dpi=130); plt.close(fig)
    # drawdown
    fig, ax = plt.subplots(figsize=(11, 4.2))
    for cfg, g in ts.groupby("config", sort=False):
        dd = g["value"] / g["value"].cummax() - 1
        ax.plot(g["t"], dd, label=f"{labels.get(cfg, cfg)} (worst {pct(dd.min())})", color=colors.get(cfg), lw=1)
    ax.set_ylabel("Drawdown from peak"); ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.legend(loc="lower left"); ax.grid(alpha=.3); oosline(ax); ax.set_title(f"Section B proxy: drawdown (monthly), {span}")
    fig.tight_layout(); paths["drawdown"] = os.path.join(outdir, "drawdown.png"); fig.savefig(paths["drawdown"], dpi=130); plt.close(fig)
    # SGOV weight
    fig, ax = plt.subplots(figsize=(11, 3.6))
    g = ts[ts["config"] == OPT_CFG]
    if len(g): ax.fill_between(g["t"], g["w_SGOV"], step="post", alpha=.5, color=colors[OPT_CFG], label="Optimized triggers: SGOV target weight")
    g = ts[ts["config"] == ORIG_CFG]
    if len(g): ax.step(g["t"], g["w_SGOV"], where="post", color=colors[ORIG_CFG], lw=0.8, label="Original triggers (deploys SGOV into declines)")
    ax.axhline(0.05, color="gray", lw=0.8, ls=":", label="Base SGOV target 5%")
    ax.set_ylim(0, 0.6); ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=.3); oosline(ax); ax.set_title(f"SGOV (T-bill) weight after triggers, {span}")
    fig.tight_layout(); paths["sgov"] = os.path.join(outdir, "sgov_weight.png"); fig.savefig(paths["sgov"], dpi=130); plt.close(fig)
    return paths

# --------------------------------------------------------------- main
SIG_COLS = ["t1_sp500_close", "t1_sp500_dd", "t1_sma10", "t2_spmo_minus_spx_month", "t4_relpb_z", "t4_relpb_d12"]

def load_signals(S, store_dir, monthly_csv):
    """Phase 1 monthly signals (complete months only) + latest JSON + SPMO/QUAL monthly total returns.

    Returns dict(src, sig, latest, fwd_src, mom_minus_qual). t4_relpb_d12 is a 12-month LOG change of the
    relative multiple (exp(d12) - 1 is the percent change). Falls back to the research signals only if the
    Phase 1 file is missing; the provenance log says which was used."""
    csv_p = os.path.join(store_dir, "signals_monthly.csv"); js_p = os.path.join(store_dir, "signals_latest.json")
    mtime = lambda q: dt.datetime.fromtimestamp(os.path.getmtime(q)).strftime("%Y-%m-%d %H:%M")
    out = dict(latest=None)
    if os.path.exists(csv_p):
        raw = pd.read_csv(csv_p)
        miss = [c for c in ["month", "month_complete"] + SIG_COLS if c not in raw.columns]
        if miss: raise SystemExit(f"[schema] {csv_p} is missing columns {miss} (checker/DATA_FORMATS.md v1.1)")
        comp = raw[raw["month_complete"].astype(str).str.lower().isin(["true", "1"])].copy()
        comp.index = pd.PeriodIndex(comp["month"], freq="M")
        out.update(src="phase1", sig=comp)
        S.log.append(dict(input="signals", source="phase1", path=csv_p, rows=len(comp), modified=mtime(csv_p)))
        if os.path.exists(js_p):
            out["latest"] = json.load(open(js_p))
            S.log.append(dict(input="signals_latest", source="phase1", path=js_p, rows=1, modified=mtime(js_p)))
        else:
            S.log.append(dict(input="signals_latest", source="missing (derived from signals_monthly.csv)", path=js_p, rows=0, modified=""))
        if os.path.exists(monthly_csv):
            m = pd.read_csv(monthly_csv, usecols=["month", "ticker", "month_complete", "ret_m"])
            m = m[m["month_complete"].astype(str).str.lower().isin(["true", "1"]) & m["ticker"].isin(["SPMO", "QUAL"])]
            w = m.pivot(index="month", columns="ticker", values="ret_m"); w.index = pd.PeriodIndex(w.index, freq="M")
            out.update(mom_minus_qual=(w["SPMO"] - w["QUAL"]).dropna(), fwd_src="phase1")
            S.log.append(dict(input="spmo_qual_monthly_returns", source="phase1", path=monthly_csv, rows=len(w), modified=mtime(monthly_csv)))
        else:
            out.update(mom_minus_qual=None, fwd_src="missing")
            S.log.append(dict(input="spmo_qual_monthly_returns", source="missing", path=monthly_csv, rows=0, modified=""))
        return out
    # ---- fallback: research signals, mapped to the Phase 1 column names
    df_, sig_ = engine()[0], engine()[1]
    sig = pd.DataFrame({"t1_sp500_close": sig_["SPX"], "t1_sp500_dd": sig_["DD"], "t1_sma10": sig_["SMA10"],
                        "t2_spmo_minus_spx_month": sig_["X"], "t4_relpb_z": sig_["RELPB_Z"], "t4_relpb_d12": sig_["RELPB_D12"]})
    sig["month"] = sig.index.astype(str)
    out.update(src="research-fallback", sig=sig, mom_minus_qual=(df_["MOM"] - df_["QUAL"]), fwd_src="research-fallback")
    S.log.append(dict(input="signals", source="research-fallback (Phase 1 signals_monthly.csv missing)",
                      path=f"{RESEARCH}/data.py signals()", rows=len(sig), modified=""))
    return out

def signal_readings(sg):
    """Latest T1/T2/T4 readings and the T2 hit rate, all from the loaded signals."""
    sig, lat = sg["sig"], sg["latest"] or {}
    r = dict(src=sg["src"])
    # T4: latest month with official (French) values; d12 is a LOG change
    t4j = lat.get("t4_latest_french")
    if t4j and t4j.get("t4_relpb_z") is not None:
        r["t4"] = dict(month=t4j["month"], z=float(t4j["t4_relpb_z"]), d12=float(t4j["t4_relpb_d12"]))
    else:
        t4 = sig[["t4_relpb_z", "t4_relpb_d12"]].dropna()
        r["t4"] = dict(month=str(t4.index[-1]), z=float(t4["t4_relpb_z"].iloc[-1]), d12=float(t4["t4_relpb_d12"].iloc[-1])) if len(t4) else None
    if r["t4"]:
        r["t4"]["pct12"] = float(np.exp(r["t4"]["d12"]) - 1)
        r["t4"]["fires"] = r["t4"]["z"] > T4_Z_MIN and r["t4"]["d12"] > T4_D12_LOG_MIN
    lc = lat.get("latest_complete_month") or {}
    if lc.get("t4_relpb_z_nowcast") is not None and lc.get("t4_relpb_d12_nowcast") is not None:
        r["t4_nowcast"] = dict(month=lc["month"], z=float(lc["t4_relpb_z_nowcast"]), d12=float(lc["t4_relpb_d12_nowcast"]),
                               pct12=float(np.exp(float(lc["t4_relpb_d12_nowcast"])) - 1))
    # T1: latest complete month
    t1 = sig[["t1_sp500_close", "t1_sp500_dd", "t1_sma10"]].dropna()
    if len(t1):
        x = t1.iloc[-1]; r["t1"] = dict(month=str(t1.index[-1]), dd=float(x["t1_sp500_dd"]), close=float(x["t1_sp500_close"]), sma=float(x["t1_sma10"]))
    cp = lat.get("current_partial_month")
    if cp and cp.get("t1_sp500_dd") is not None: r["t1_partial"] = dict(month=cp["month"], dd=float(cp["t1_sp500_dd"]))
    # T2: last three complete months + PRD rule (3 straight months behind AND cumulative shortfall >= 1.5%)
    X = sig["t2_spmo_minus_spx_month"].dropna()
    if len(X) >= 3:
        last3 = X.iloc[-3:]; streak = 0
        for v in X.values[::-1]:
            if v < 0: streak += 1
            else: break
        r["t2"] = dict(months=[str(i) for i in last3.index], vals=[float(v) for v in last3.values], streak=streak,
                       cum3=float(last3.sum()), fires=bool((last3 < 0).all() and last3.sum() <= -0.015))
    # T2 hit rate (same definition as the research: 3 consecutive negative months; next 6 months of MOM - QUAL)
    mq = sg.get("mom_minus_qual")
    if mq is not None and len(X):
        neg = (X < 0).rolling(3).sum() == 3
        fwd = mq.reindex(X.index).rolling(6).sum().shift(-6)
        f = fwd[neg].dropna()
        r["t2_hit"] = dict(mean=float(f.mean()) if len(f) else float("nan"), share_lag=float((f < 0).mean()) if len(f) else float("nan"),
                           n_signals=int(neg.sum()), n_with_fwd=len(f), start=str(X.index[0]), end=str(X.index[-1]))
    return r

BOOL_TRUE = {"true", "1", "yes", "y", "t"}; BOOL_FALSE = {"false", "0", "no", "n", "f"}
def parse_bool(v):
    """Robust True/False parser for Phase 4 flags (executed). Blank/unknown -> None (never guessed)."""
    if v is None or (isinstance(v, float) and np.isnan(v)): return None
    if isinstance(v, (bool, np.bool_)): return bool(v)
    t = str(v).strip().lower()
    return True if t in BOOL_TRUE else (False if t in BOOL_FALSE else None)

RELEASE_RE = re.compile(r"\b(T[1-6]) released\b")
APPROVAL_VALUES = {"pending", "approved", "rejected", "replay-auto"}   # replay-auto = historical replay, no human approval
T1_TIER = {"normal": 0, "defensive": 1, "escalated": 2}                # Phase 4 t1_state -> SGOV tier (0: target, 1: 35%, 2: 50%)
TIER_NAME = {0: "normal", 1: "defensive 35%", 2: "escalated 50%"}

def _first(g, col):
    if col not in g.columns: return None
    v = g[col].dropna()
    return v.iloc[0] if len(v) else None

def phase4_events(dlog):
    """One row per Phase 4 run with the triggers in effect, releases, T1 tier and T2/T4 states.

    Phase 4 excludes released triggers from triggers_fired. A release is read from (in order) the per-trigger
    state column (t2_state/t4_state == "released"; t1_state back to "normal" after defensive/escalated is
    handled in compare/transitions), the reason text ("T1 released ..."), or a trade_kind containing
    "release". trade_kind values rebalance / rebalance+sweep / sweep / blank never imply a release.
    Rows are counted, never summed by trade_kind (SGOV is already netted to one trade per run)."""
    key = "run_id" if "run_id" in dlog.columns else "run_date"
    rows = []
    for k, g in dlog.groupby(key, sort=False):
        fired = sorted({t for v in g["triggers_fired"].dropna().astype(str) for t in v.split(";") if t.strip()})
        rel = {m for v in g["reason"].dropna().astype(str) for m in RELEASE_RE.findall(v)}
        for t in ("T2", "T4"):
            if str(_first(g, f"{t.lower()}_state") or "").lower() == "released": rel.add(t)
        if "trade_kind" in g.columns and g["trade_kind"].astype(str).str.contains("release", case=False).any() and not rel:
            rel = {"(release, trigger not named)"}
        ex = [parse_bool(v) for v in g["executed"]] if "executed" in g.columns else []
        asof = g["asof_date"].iloc[0] if "asof_date" in g.columns else g["data_timestamp"].iloc[0]
        t1s = _first(g, "t1_state"); gf = _first(g, "t6_glide_fraction")
        rows.append(dict(run=k, run_date=g["run_date"].iloc[0], month=str(asof)[:7], mode=_first(g, "mode") or "",
                         in_effect=";".join(fired), released=";".join(sorted(rel)),
                         t1_state=t1s or "", t2_state=_first(g, "t2_state") or "", t4_state=_first(g, "t4_state") or "",
                         t6_step=_first(g, "t6_step") or "", t6_glide_fraction=(round(float(gf), 4) if gf is not None else None),
                         n_rows=len(g), n_trades=int(g["trade_ticker"].notna().sum()) if "trade_ticker" in g.columns else None,
                         trade_kinds=";".join(sorted(set(g["trade_kind"].dropna().astype(str)))) if "trade_kind" in g.columns else "",
                         approval_status=";".join(sorted(set(g["approval_status"].fillna("").astype(str)))),
                         executed=("True" if ex and all(e is True for e in ex) else "False" if ex and all(e is False for e in ex) else "mixed/blank" if ex else "")))
    return pd.DataFrame(rows, columns=["run", "run_date", "month", "mode", "in_effect", "released", "t1_state", "t2_state", "t4_state",
                                       "t6_step", "t6_glide_fraction", "n_rows", "n_trades", "trade_kinds", "approval_status", "executed"])

def p4_transitions(ev):
    """Per run, the T1/T2/T4 state changes since the previous logged run.
    T1 uses the tier from t1_state (normal/defensive/escalated), so 35% -> 50% escalation is a T1 change;
    falls back to in/out of triggers_fired when t1_state is absent. T2/T4: entering triggers_fired or released."""
    out = []; prev = dict(T1=0, T2=0, T4=0)
    for r in ev.itertuples():
        eff = set(t for t in r.in_effect.split(";") if t); rel = set(r.released.split(";"))
        t1 = T1_TIER.get(str(r.t1_state).lower(), 1 if "T1" in eff else 0) if r.t1_state else (1 if "T1" in eff else 0)
        cur = dict(T1=t1, T2=int("T2" in eff), T4=int("T4" in eff))
        ch = {}
        for t in ("T1", "T2", "T4"):
            if cur[t] != prev[t] or (t in rel and prev[t] == 0 and cur[t] == 0):
                ch[t] = (prev[t], cur[t] if not (t in rel and cur[t]) else 0)
        out.append(ch); prev = cur
    return out

def _derived_changes(derived):
    """Derived-log month -> {trigger: (from, to)}; T1 tiers from the SGOV weight, T2/T4 on/off from the equity mix."""
    def tier(w): return 2 if w > 0.49 else (1 if w > 0.34 else 0)
    def t4(g, c): return int(g / (1 - c) < 0.20 / 0.95 - 1e-3)   # derived-log weights are rounded to 4 dp
    def t2(m, c): return int(m / (1 - c) < 0.35 / 0.95 - 1e-3)
    out = {}
    for r in derived.itertuples():
        d = {}
        for t in str(r.triggers_changed).split(";"):
            if t == "T1": d[t] = (tier(r.from_w_SGOV), tier(r.to_w_SGOV))
            elif t == "T4": d[t] = (t4(r.from_w_GROWTH, r.from_w_SGOV), t4(r.to_w_GROWTH, r.to_w_SGOV))
            elif t == "T2": d[t] = (t2(r.from_w_SPMO, r.from_w_SGOV), t2(r.to_w_SPMO, r.to_w_SGOV))
        out[str(r.run_date)] = d
    return out

def _fmt(ch):
    def one(t, a, b):
        return f"T1 {TIER_NAME[a]}→{TIER_NAME[b]}" if t == "T1" else f"{t} {'on' if b else 'off'}"
    return "; ".join(one(t, *ch[t]) for t in sorted(ch))

def compare_logs(ev, derived):
    """Month-by-month comparison of Phase 4 T1/T2/T4 state changes (incl. T1 tier escalations and releases)
    vs the research-engine derived log. Covers every Phase 4 run month AND every derived change month
    inside the Phase 4 window, so a derived change with no Phase 4 run is reported too."""
    tr = p4_transitions(ev); dch = _derived_changes(derived) if len(derived) else {}
    p4 = {}
    for r, ch in zip(ev.itertuples(), tr):
        p4.setdefault(r.month, dict(run=r.run, ch={}, eff=r.in_effect, rel=r.released, t1=r.t1_state))
        p4[r.month]["ch"].update(ch)
    lo, hi = (min(p4), max(p4)) if p4 else ("", "")
    dmin = min(dch) if dch else None; dmax = max(dch) if dch else None
    months = sorted(set(p4) | {m for m in dch if lo <= m <= hi})
    out = []
    for m in months:
        a = p4.get(m); d = dch.get(m)
        pa = a["ch"] if a else {}; dd = d or {}
        outside = dmin is None or not (dmin <= m <= max(dmax, HEADLINE_END))
        if a is None: status, why = "MISMATCH", "derived change but no Phase 4 run that month"
        elif outside: status, why = ("no derived-log month (outside its window)" if pa else "no change either side"), ""
        elif pa == dd: status, why = ("match" if pa else "no change either side"), ""
        else:
            status = "MISMATCH"
            why = "; ".join(x for x in [
                ("only Phase 4: " + _fmt({t: pa[t] for t in pa if t not in dd})) if any(t not in dd for t in pa) else "",
                ("only derived: " + _fmt({t: dd[t] for t in dd if t not in pa})) if any(t not in pa for t in dd) else "",
                ("different transition: " + "; ".join(f"Phase 4 {_fmt({t: pa[t]})} vs derived {_fmt({t: dd[t]})}" for t in pa if t in dd and pa[t] != dd[t]))
                if any(t in dd and pa[t] != dd[t] for t in pa) else ""] if x)
        out.append(dict(month=m, run=a["run"] if a else "", phase4_in_effect=a["eff"] if a else "", phase4_t1_state=a["t1"] if a else "",
                        phase4_released=a["rel"] if a else "", phase4_changes=_fmt(pa), derived_changes=_fmt(dd), status=status, reason=why))
    return pd.DataFrame(out, columns=["month", "run", "phase4_in_effect", "phase4_t1_state", "phase4_released", "phase4_changes", "derived_changes", "status", "reason"])

def change_counts(ev, derived):
    """Per trigger: Phase 4 vs derived-log counts of fires (off->on / tier up from normal), escalations and releases."""
    tr = p4_transitions(ev); dch = _derived_changes(derived) if len(derived) else {}
    lo, hi = (ev["month"].min(), ev["month"].max()) if len(ev) else ("", "")
    def cnt(chs):
        c = {f"{t}_{k}": 0 for t in ("T1", "T2", "T4") for k in ("fire", "escalate", "release")}
        for ch in chs:
            for t, (x, y) in ch.items():
                if x == 0 and y > 0: c[f"{t}_fire"] += 1
                elif y > x: c[f"{t}_escalate"] += 1
                elif y == 0: c[f"{t}_release"] += 1
                else: c[f"{t}_escalate"] += 0
        return c
    a = cnt(tr); b = cnt([v for m, v in dch.items() if lo <= m <= hi])
    rows = [dict(trigger=t, event=k, phase4=a[f"{t}_{k}"], derived=b[f"{t}_{k}"]) for t in ("T1", "T2", "T4") for k in ("fire", "escalate", "release")
            if not (t != "T1" and k == "escalate")]
    return pd.DataFrame(rows)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phase4", help="Phase 4 output dir (decision_log.csv)")
    ap.add_argument("--phase5", help="Phase 5 output dir (metrics.csv, timeseries.csv, ...)")
    ap.add_argument("--out", default=f"{ROOT}/report")
    ap.add_argument("--start", default=HEADLINE_START,
                    help="start of the lead time-series / chart / derived-log window (YYYY-MM). Default: 1996-01")
    ap.add_argument("--end", default=HEADLINE_END,
                    help="end of the lead window (YYYY-MM). Default: 2026-09")
    ap.add_argument("--no-appendix", action="store_true",
                    help="skip appendix charts for 1965-07..2026-09 and 2015-11..2026-09")
    ap.add_argument("--strict", action="store_true", help="fail if any Phase 4/5 input falls back to research data")
    ap.add_argument("--phase5-interim", action="store_true", help="label Phase 5 inputs as INTERIM (Atlas still re-running); drop for the final strict run")
    ap.add_argument("--phase4-sample", action="store_true", help="label the Phase 4 log as SAMPLE/FIXTURE data (also automatic when any run_date is in the future)")
    ap.add_argument("--signals-dir", default=CHECKER_STORE, help="Phase 1 store with signals_monthly.csv + signals_latest.json")
    ap.add_argument("--checker-monthly", default=CHECKER_MONTHLY, help="Phase 1 monthly.csv (SPMO/QUAL total returns for the T2 hit rate)")
    a = ap.parse_args()
    out = a.out; ex = f"{out}/exports"; ch = f"{out}/charts"; sm = f"{out}/summary"
    for d in (ex, ch, sm): os.makedirs(d, exist_ok=True)
    S = Sources(a.phase4, a.phase5); sheets = {}

    # ---------- inputs
    MCOLS = ["config", "period", "CAGR", "Vol", "Sharpe", "Sortino", "MaxDD", "Calmar", "turnover", "trig_events"]
    metrics, msrc = S.get("metrics", 5, "metrics.csv", f"{RESEARCH}/results_main.csv", MCOLS)
    # Headline 1996–now metrics: always computed from the research engine unless Phase 5 already provided them.
    headline_label = f"HEADLINE {HEADLINE_START}..{HEADLINE_END}"
    has_headline = metrics is not None and metrics["period"].astype(str).str.startswith("HEADLINE").any()
    if not has_headline:
        h = research_period_metrics(HEADLINE_START, HEADLINE_END, headline_label)
        metrics = h if metrics is None else pd.concat([h, metrics], ignore_index=True)
        S.log.append(dict(input="headline_metrics", source="research-engine",
                          path=f"{RESEARCH}/engine.py run() {HEADLINE_START}..{HEADLINE_END}",
                          rows=len(h), modified=""))
    # If the user chose a window that is not already in the metrics table, compute it too.
    window_tag = f"{a.start}..{a.end}"
    if metrics is None or not metrics["period"].astype(str).str.contains(window_tag, regex=False).any():
        if a.start == HEADLINE_START and a.end == HEADLINE_END:
            wname = headline_label
        elif a.start == FULL_START and a.end == FULL_END:
            wname = f"FULL {a.start}..{a.end}"
        else:
            wname = f"WINDOW {a.start}..{a.end}"
        w = research_period_metrics(a.start, a.end, wname)
        metrics = w if metrics is None else pd.concat([w, metrics], ignore_index=True)
        S.log.append(dict(input="window_metrics", source="research-engine",
                          path=f"{RESEARCH}/engine.py run() {a.start}..{a.end}",
                          rows=len(w), modified=""))
    episodes, esrc = S.get("episodes", 5, "episodes.csv", f"{RESEARCH}/results_episodes.csv", ["episode"])
    etf, _ = S.get("etf_era", 5, "etf_era.csv", f"{RESEARCH}/results_etf_era.csv", ["sleeve", "config", "CAGR", "Sharpe", "MaxDD"])
    glide, _ = S.get("glide", 5, "glide.csv", f"{RESEARCH}/results_glide.csv", ["triggers", "glide_end", "glide_start", "Median", "P_loss", "seg31_33_IQR"])
    t5, t5src = S.get("t5_mc", 5, "t5_mc.csv", f"{RESEARCH}/results_t5_mc.csv", ["scenario", "reserve", "policy", "P_funded_with_B"])
    t3, _ = S.get("t3_snapshot", 5, "t3_snapshot.csv", f"{RESEARCH}/t3_snapshot.csv", ["ticker", "n_fail"])
    sweep, _ = S.get("sweep", 5, "sweep_results.csv", f"{RESEARCH}/sweep_results.csv", ["name", "FULL_Sharpe"])
    sweep1, _ = S.get("sweep_t1def", 5, "sweep_t1def.csv", f"{RESEARCH}/sweep_t1def.csv", ["name", "IS_Sharpe", "OOS_Sharpe"])
    validation, vsrc = S.get("validation", 5, "validation.csv", None, ["trigger", "metric", "research_value", "checker_value", "pass"])
    ts, tssrc = S.get("timeseries", 5, "timeseries.csv", None, ["date", "config", "value"] + WCOLS)
    if ts is None:
        ts = research_timeseries(a.start, a.end); tssrc = "research-engine"
        S.log[-1].update(source="research-engine", path=f"{RESEARCH}/engine.py run() via configs.py", rows=len(ts))
    else:
        ts["config"] = ts["config"].map(lambda c: CFG_ALIASES.get(str(c).lower(), c))
    dlog, dsrc = S.get("decision_log", 4, "decision_log.csv", None,
                       ["run_date", "data_timestamp", "triggers_fired", "reason", "approval_status"])
    if dlog is None:
        dlog = research_decision_log(a.start, a.end); dsrc = "research-engine-derived"
        S.log[-1].update(source=dsrc, path=f"{RESEARCH}/engine.py (optimized path, state changes only)", rows=len(dlog))
    p4_label = ""; p4ev = None; p4cmp = None
    if dsrc == "phase4":
        future = pd.to_datetime(dlog["run_date"], errors="coerce") > pd.Timestamp(dt.date.today())
        is_replay = (("mode" in dlog.columns and dlog["mode"].astype(str).str.lower().eq("replay").any())
                     or dlog["approval_status"].astype(str).str.lower().eq("replay-auto").any())
        is_sample = (a.phase4_sample or bool(future.any())) and not is_replay
        p4_kind = "historical replay (simulation)" if is_replay else "sample/fixture" if is_sample else "live" if len(dlog) else "none"
        p4_label = ("historical replay (simulation), not live decisions" if is_replay else
                    "SAMPLE/FIXTURE data (not live decisions)" if is_sample else
                    "header only: no checker runs logged yet" if len(dlog) == 0 else "live checker runs")
        unknown = sorted(set(dlog["approval_status"].dropna().astype(str).str.lower()) - APPROVAL_VALUES)
        if unknown: print(f"warn: unknown approval_status values {unknown} (expected {sorted(APPROVAL_VALUES)})")
        dlog.insert(0, "data_kind", p4_kind)
        if "executed" in dlog.columns: dlog["executed"] = dlog["executed"].map(parse_bool)
        S.log[-1]["source"] = {"historical replay (simulation)": "phase4 (historical replay, simulation)",
                               "sample/fixture": "phase4 (SAMPLE/FIXTURE)"}.get(p4_kind, "phase4")
        p4ev = phase4_events(dlog)
        p4deriv = research_decision_log(a.start, a.end)
        p4cmp = compare_logs(p4ev, p4deriv); p4cnt = change_counts(p4ev, p4deriv)
    if a.strict and a.phase5_interim: raise SystemExit("--strict cannot be combined with --phase5-interim (final run needs final Phase 5 output)")
    if a.strict:
        bad = [l["input"] for l in S.log if not str(l["source"]).startswith(("phase4", "phase5"))]
        if bad: raise SystemExit(f"--strict: these inputs did not come from Phase 4/5: {bad}")

    # ---------- 1. exports
    write_table(dlog, "decision_log", f"Decision log (source: {dsrc}{' · ' + p4_label if p4_label else ''})", ex, sheets)
    if p4ev is not None:
        write_table(p4ev, "phase4_runs", f"Phase 4 runs: triggers in effect, releases, approval ({p4_label})", ex, sheets)
        write_table(p4cnt, "phase4_vs_derived_counts", f"T1/T2/T4 state changes, Phase 4 vs research-derived log ({p4_label})", ex, sheets)
        write_table(p4cmp, "phase4_vs_derived", f"Phase 4 log vs research-derived log, T1/T2/T4 state changes by month ({p4_label})", ex, sheets)
    write_table(metrics, "metrics_raw", f"Backtest metrics, raw (source: {msrc})", ex, sheets)
    write_table(fmt_metrics(metrics), "metrics", f"Backtest metrics (source: {msrc})", ex, sheets)
    if episodes is not None:
        ep = episodes.copy()
        if "config" not in ep.columns:  # research wide format -> long
            long = []
            for _, r in ep.iterrows():
                for c in ep.columns:
                    if c in ("episode", "S&P500 TR") or c.endswith("| worst DD"): continue
                    long.append(dict(episode=r["episode"], config=c, sp500_tr=r.get("S&P500 TR"), period_return=r[c], worst_dd=r.get(c + " | worst DD")))
            ep = pd.DataFrame(long)
        write_table(ep, "episodes", f"Episode replays (source: {esrc})", ex, sheets)
        epf = ep.copy()
        for c in ["sp500_tr", "period_return", "worst_dd"]: epf[c] = epf[c].map(pct)
        write_table(epf, "episodes_formatted", f"Episode replays, formatted (source: {esrc})", ex, sheets)
    else: ep = None
    # time series + consistency check against metrics
    ts = ts.sort_values(["config", "date"], kind="stable")
    ts["drawdown"] = ts.groupby("config")["value"].transform(lambda v: v / v.cummax() - 1)
    ts.to_csv(f"{ex}/timeseries.csv", index=False)
    chk = []
    rf = None
    if tssrc == "research-engine": rf = engine()[0]["RF"]
    headp = [p for p in metrics["period"].unique() if str(p).startswith("HEADLINE")]
    fullp = [p for p in metrics["period"].unique() if str(p).startswith("FULL")]
    window_tag = f"{a.start}..{a.end}"
    matchp = [p for p in metrics["period"].unique() if window_tag in str(p)]
    if not matchp:
        matchp = headp if (a.start, a.end) == (HEADLINE_START, HEADLINE_END) else fullp
    lead_period = matchp[0] if matchp else (headp[0] if headp else (fullp[0] if fullp else "FULL"))
    for cfg, g in ts.groupby("config"):
        v = g["value"].values; rets = pd.Series(v).pct_change(); rets.iloc[0] = v[0] - 1
        n = len(v); cagr = v[-1] ** (12 / n) - 1; mdd = (pd.Series(v) / pd.Series(v).cummax() - 1).min()
        row = metrics[(metrics["config"] == cfg) & (metrics["period"].isin(matchp))]
        if len(row):
            chk.append(dict(config=cfg, check="CAGR", from_timeseries=round(cagr, 5), from_metrics=round(float(row["CAGR"].iloc[0]), 5)))
            chk.append(dict(config=cfg, check="MaxDD", from_timeseries=round(mdd, 5), from_metrics=round(float(row["MaxDD"].iloc[0]), 5)))
    chk = pd.DataFrame(chk)
    if len(chk):
        chk["abs_diff"] = (chk["from_timeseries"] - chk["from_metrics"]).abs().round(5); chk["match_0.1pt"] = chk["abs_diff"] < 0.001
    write_table(chk, "consistency_check", f"Time series vs metrics table ({lead_period})", ex, sheets)
    p5_tag = " — INTERIM (Atlas re-running)" if a.phase5_interim else ""
    if validation is not None:
        validation = validation.copy()
        validation.insert(2, "label", validation["metric"].astype(str).map(lambda m_:
            "LIKE-FOR-LIKE: research rules applied to the replay's own prices (not the 12.4% headline)" if "like_for_like" in m_ else
            "headline 1996–now (checker-validated lead)" if m_.startswith("headline_1996") else ""))
        if "like_for_like" in " ".join(validation["metric"].astype(str)):
            hv = validation[validation["metric"].astype(str).str.startswith("headline_1996.optimized.CAGR")]
            if len(hv): validation["label"] = validation["label"].str.replace("12.4%", pct(float(hv["checker_value"].iloc[0])), regex=False)
        write_table(validation, "validation", f"Phase 5 validation (source: {vsrc}{p5_tag})", ex, sheets)
        S.log.append(dict(input="validation_summary", source=f"{vsrc}{p5_tag}", path="", rows=len(validation),
                          modified=f"{int(validation['pass'].map(parse_bool).fillna(False).sum())}/{len(validation)} pass"))

    # ---------- 2. charts (lead window = default 1996-01..2026-09)
    charts = make_charts(ts, ch, note=LEAD_NOTE if tssrc == "phase5" else "")
    if not a.no_appendix:
        for label, start, end in APPENDIX_WINDOWS:
            if (start, end) == (a.start, a.end):
                continue
            sub = os.path.join(ch, f"appendix_{label}")
            os.makedirs(sub, exist_ok=True)
            paths = make_charts(research_timeseries(start, end), sub, note=APPENDIX_NOTE)
            for k, v in paths.items():
                charts[f"appendix_{label}_{k}"] = v
            S.log.append(dict(input=f"appendix_charts_{label}", source=f"research-engine ({APPENDIX_NOTE}; intentionally not Phase 5)",
                              path=f"{RESEARCH}/engine.py run() {start}..{end}",
                              rows=3, modified=""))

    # ---------- 3. trigger summary (all figures from loaded data)
    def M(cfg, per, col):
        r = metrics[(metrics["config"] == cfg) & (metrics["period"].str.startswith(per))]
        return float(r[col].iloc[0]) if len(r) else float("nan")
    def E(epi, cfg, col):
        if ep is None: return float("nan")
        r = ep[(ep["episode"].str.startswith(epi)) & (ep["config"] == cfg)]
        return float(r[col].iloc[0]) if len(r) else float("nan")
    def V(trig, short=False):
        if validation is None: return P5
        r = validation if trig == "*" else validation[validation["trigger"].astype(str) == trig]
        if not len(r): return P5
        def f(v):
            try: return f"{float(v):.4g}"
            except (TypeError, ValueError): return str(v)
        ok = r["pass"].map(lambda v: str(v).strip().lower() in ("true", "1", "pass"))
        if short:
            bad = r[~ok]
            return f"{int(ok.sum())}/{len(r)} checks pass" + ("" if not len(bad) else "; FAIL: " + ", ".join(bad["metric"].astype(str)))
        return "; ".join(f"{x.metric}: research {f(x.research_value)} vs checker {f(x.checker_value)} ({'pass' if k else 'FAIL'})" for (_, x), k in zip(r.iterrows(), ok))
    def L(trig):
        if dsrc != "phase4": return P4
        if not len(p4ev): return "no runs in Phase 4 log yet (header only)"
        n = int(p4ev["in_effect"].str.split(";").map(lambda x: trig in x).sum())
        nr = int(p4ev["released"].str.split(";").map(lambda x: trig in x).sum())
        appr = p4ev[p4ev["in_effect"].str.split(";").map(lambda x: trig in x)]["approval_status"].unique().tolist()
        tag = "REPLAY" if p4_label.startswith("historical replay") else "SAMPLE" if p4_label.startswith("SAMPLE") else "live"
        extra = ""
        if trig in ("T1", "T2", "T4"):
            c = p4cnt[p4cnt["trigger"] == trig].set_index("event")
            extra = "; fires " + f"{c.loc['fire','phase4']} (derived {c.loc['fire','derived']})" + \
                    (f", escalations {c.loc['escalate','phase4']} (derived {c.loc['escalate','derived']})" if trig == "T1" else "") + \
                    f", releases {c.loc['release','phase4']} (derived {c.loc['release','derived']})"
            nr = 0
        notes = dlog["data_notes"].dropna().astype(str) if "data_notes" in dlog.columns else pd.Series(dtype=str)
        if n == 0 and len(notes) and notes.str.contains(f"skipped: {trig}\\b", regex=True).all():
            extra += f"; skipped in every run (no point-in-time data; see data_notes)"
        elif n == 0 and trig in ("T5", "T6") and len(p4ev) and p4ev["month"].max() < ("2029-01" if trig == "T5" else "2030-10"):
            extra += f"; not scheduled within the log window (ends {p4ev['month'].max()})"
        if trig == "T6":
            gf = p4ev["t6_glide_fraction"].dropna()
            if len(gf): extra += f"; glide fraction {gf.min():.3f}→{gf.max():.3f} (= (m−33)/27 at quarter-end)"
        return (f"{tag}: in effect in {n} of {len(p4ev)} run(s)" + (f", released in {nr}" if nr else "") + extra +
                (f"; approval: {', '.join(appr)}" if n else ""))
    T1O = "T1 optimized (defensive tiers + SMA re-entry)"; T1R = "T1 original (deploy SGOV, scaled 10-15%)"
    T2O = "T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold)"; T2R = "T2 original (3 mo, shift 17.5 pts, exit on reversal)"
    T4O = "T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5)"
    base_is, base_oos = M(BASE_CFG, "IS", "Sharpe"), M(BASE_CFG, "OOS", "Sharpe")
    s1 = sweep1[sweep1["name"].str.contains("sma-exit")] if sweep1 is not None else None
    s1_beat = int(((s1["IS_Sharpe"] > base_is) & (s1["OOS_Sharpe"] > base_oos)).sum()) if s1 is not None else None
    s2 = sweep[sweep["name"].str.match(r"^T2 ")] if sweep is not None else None
    s4 = sweep[sweep["name"].str.startswith("T4")] if sweep is not None else None
    # Latest T1/T2/T4 readings + T2 hit rate from Phase 1 signals (research signals only if the file is missing)
    sg = load_signals(S, a.signals_dir, a.checker_monthly)
    if a.strict and sg["src"] != "phase1": raise SystemExit("--strict: Phase 1 signals_monthly.csv missing; would fall back to research signals")
    rd = signal_readings(sg)
    sig_tag = "Phase 1 signals" if sg["src"] == "phase1" else "research signals (Phase 1 file missing)"
    t4r, t2r, t1r, hit = rd.get("t4"), rd.get("t2"), rd.get("t1"), rd.get("t2_hit")
    t4_txt = ""
    if t4r:
        t4_txt = (f" Latest official reading ({t4r['month']}, {sig_tag}): z = {num(t4r['z'])}, relative multiple {pct(t4r['pct12'],1,True)} over 12 months "
                  f"(log {num(t4r['d12'],3)} vs threshold log {num(T4_D12_LOG_MIN,3)}) → {'FIRING' if t4r['fires'] else 'not firing'}.")
        nc = rd.get("t4_nowcast")
        if nc: t4_txt += f" XLK/SPY nowcast for {nc['month']} (proxy, not acted on): z = {num(nc['z'])}, {pct(nc['pct12'],1,True)} (log {num(nc['d12'],3)})."
    t2_txt = ""
    if hit:
        t2_txt += (f" Hit rate ({sig_tag}, {hit['start']}..{hit['end']}): after {hit['n_signals']} months ending a 3-month SPMO-behind streak"
                   f" ({hit['n_with_fwd']} with 6 months of follow-up), SPMO beat QUAL over the next 6 months by {pct(hit['mean'],1,True)} on average;"
                   f" {pct(hit['share_lag'],0)} were followed by SPMO lagging QUAL.")
    if t2r:
        t2_txt += (f" Latest ({t2r['months'][0]}..{t2r['months'][-1]}): SPMO − S&P {', '.join(pct(v,1,True) for v in t2r['vals'])}; streak {t2r['streak']} month(s),"
                   f" 3-mo sum {pct(t2r['cum3'],1,True)} → {'FIRING' if t2r['fires'] else 'not firing'}.")
    t1_txt = ""
    if t1r:
        t1_txt = (f" Latest ({t1r['month']}, {sig_tag}): S&P {pct(t1r['dd'])} below 52-week high, close {t1r['close']:,.0f} vs 10-mo MA {t1r['sma']:,.0f}"
                  f" → {'tier 2' if t1r['dd'] >= 0.15 else ('tier 1' if t1r['dd'] >= 0.10 else 'not firing')}.")
        if rd.get("t1_partial"): t1_txt += f" Partial {rd['t1_partial']['month']} (not acted on): {pct(rd['t1_partial']['dd'])} below high."
    def G(trg, end, start):
        r = glide[(glide["triggers"].str.startswith(trg)) & (glide["glide_end"].str.contains(end)) & (glide["glide_start"].astype(str).str.startswith(start))]
        return r.iloc[0] if len(r) else None
    gn, gg = G("optimized", "none", "-"), G("optimized", "10/50/5/35", "2030.75")
    def T5(scen, y, pol):
        r = t5[(t5["scenario"].str.startswith(scen)) & (np.isclose(t5["reserve_yield"], y)) & (t5["policy"].str.startswith(pol))]
        return float(r["P_funded_with_B"].iloc[0]) if len(r) else float("nan")
    act = t3[t3["n_fail"] >= 2]["ticker"].tolist(); watch = t3[t3["n_fail"] == 1]["ticker"].tolist()
    etf_row = lambda sl, cfg: etf[(etf["sleeve"].str.contains(sl)) & (etf["config"] == cfg)]
    lag_q = float(etf_row("QQQ", "Combined optimized")["CAGR"].iloc[0] - etf_row("QQQ", "Baseline")["CAGR"].iloc[0])
    lag_b = float(etf_row("11-name", "Combined optimized")["CAGR"].iloc[0] - etf_row("11-name", "Baseline")["CAGR"].iloc[0])
    primary_prefix = "HEADLINE" if headp else "FULL"
    primary_label = lead_period
    full_label = next((p for p in fullp), "FULL 1965-07..2026-09")

    # T5 funding order: approved = proportional sales of overweight holdings (Claire Huang, Nov 29, 2026; PRD 4f37f65)
    if dsrc == "phase4" and "t5_funding" in dlog.columns:
        bad_ = set(dlog["t5_funding"].dropna().astype(str).str.strip()) - {"", "proportional_overweight"}
        if bad_: print(f"[warn] Phase 4 t5_funding values {sorted(bad_)} differ from the approved 'proportional_overweight'", file=sys.stderr)
    # Phase 4 replay facts (all from files): like-for-like CAGR, hindsight, T3 skipped, SGOV peaks after drift
    replay_lim = ""; replay_head = ""
    if dsrc == "phase4" and p4_label.startswith("historical replay"):
        lfl = validation[validation["metric"].astype(str).str.contains("like_for_like.CAGR")] if validation is not None else pd.DataFrame()
        lfl_txt = (f"like-for-like research value {pct(float(lfl['research_value'].iloc[0]))} CAGR (research rules applied to the replay's own prices) vs replay {pct(float(lfl['checker_value'].iloc[0]))}"
                   if len(lfl) else "like-for-like value " + P5)
        notes = dlog["data_notes"].dropna().astype(str) if "data_notes" in dlog.columns else pd.Series(dtype=str)
        t3_all = bool(len(notes)) and notes.str.contains("skipped: T3").all()
        nmonths = None; peaks = []
        if os.path.exists(REPLAY_NAV):
            nv = pd.read_csv(REPLAY_NAV, index_col=0); nmonths = len(nv)
            runs = set(dlog["asof_date"].astype(str).str[:7]) if "asof_date" in dlog.columns else set()
            for lo_, hi_ in [("2000-01", "2002-12"), ("2008-01", "2009-12"), ("2020-01", "2020-12")]:
                w_ = nv.loc[lo_:hi_, "replay_sgov_w_after"]
                if len(w_): peaks.append((w_.idxmax(), float(w_.max()), w_.idxmax() in runs))
            S.log.append(dict(input="replay_nav", source="phase5 (validation/results/phase4_replay)", path=REPLAY_NAV, rows=nmonths,
                              modified=dt.datetime.fromtimestamp(os.path.getmtime(REPLAY_NAV)).strftime("%Y-%m-%d %H:%M")))
        tk_ = dlog.get("trade_ticker", dlog.get("ticker")); post_max = float(pd.to_numeric(dlog.loc[tk_ == "SGOV", "to_weight"], errors="coerce").max()) if tk_ is not None else float("nan")
        drift = [f"{pct(v)} ({m})" for m, v, r in peaks if v > 0.5005 and not r and post_max <= 0.5005]
        replay_lim = (f"- **Replay hindsight:** the Phase 4 replay holds today's 11 growth names back to 1996 (proxied before they list), so its extra return over the {pct(M(OPT_CFG,primary_prefix,'CAGR'))} headline ({lfl_txt}) is **not evidence for the strategy**.\n"
                      + (f"- **T3 skipped** in all {dlog['run_id'].nunique() if 'run_id' in dlog.columns else len(notes)} replay runs: no point-in-time fundamentals history exists.\n" if t3_all else "")
                      + (f"- **SGOV peaks above 50% in the replay** ({', '.join(drift)}) are month-end weights after drift in months without a run, not post-trade weights; post-trade SGOV in the replay log peaks at {pct(post_max)} (the 50% tier).\n" if drift else ""))
        replay_head = (f"> **Replay reproduction:** {lfl_txt}. That like-for-like figure is not the {pct(M(OPT_CFG,primary_prefix,'CAGR'))} headline: the gap is hindsight selection of today's 11 names. "
                       + ("T3 is skipped in every replay run (no point-in-time fundamentals). " if t3_all else "")
                       + (f"SGOV peaks {', '.join(drift)} are month-end weights after drift, not post-trade weights.\n\n" if drift else "\n\n"))

    trig = [
     ("T5 · Section A funding support (priority 1)",
      "Each January 2029–2032: watch if Section A < 95% of its 7% growth path **and** a 5% forward projection misses the $458,112 reserve. Act only in January 2033: transfer min(shortfall, Section B), raised by selling down every overweight Section B holding proportionally (sized to each holding's overweight against target), not SGOV first. **Approved deviation from the PRD (Nov 29, 2026, signed off by Claire Huang;** PRD/README commit 4f37f65); SGOV-first remains an optional setting. Books stay separate.",
      "Hard requirement: the ten $50,000 payments (2033–2042) must be funded with high certainty. An early SGOV earmark gives up growth.",
      f"Monte Carlo ({t5src}), 2% reserve yield: P(funded with B) {pct(T5('historical',0.02,'no earmark'))} with transfer-in-2033-only vs {pct(T5('historical',0.02,'T5 earmark'))} with early earmark; equity −3%/yr haircut: {pct(T5('haircut',0.02,'no earmark'))} vs {pct(T5('haircut',0.02,'T5 earmark'))}. Model, not a backtest."),
     ("T6 · Horizon glide (priority 2)",
      "Move from 35/40/20/5 toward 10/50/5/35 (SPMO/QUAL/Growth/SGOV) by the research monthly fraction a = clip((m−33)/27, 0, 1), m = 0 at January 2028, evaluated at each quarter-end close and traded quarterly. First move Q4 2030 (a = 2/27). The January 2033 trade uses December 2032 data, so it lands at a = 26/27 (≈ 10.9/49.6/5.6/33.9); the exact end mix arrives the following quarter.",
      "Narrows the 2031→2033 outcome range Laura must quote to co-sponsors in 2031, and builds SGOV for the 2033 reserve.",
      (f"{int(gg['n_windows'])} rolling 5-yr windows, optimized T1+T2+T4: 2031→33 return IQR {num(gn['seg31_33_IQR'],3)} → {num(gg['seg31_33_IQR'],3)} with glide; median end value {usdk(gn['Median'])} → {usdk(gg['Median'])}; P(loss) {pct(gn['P_loss'])} → {pct(gg['P_loss'])}." if gn is not None and gg is not None else P5)),
     ("T1 · Market correction: defend, then redeploy (priority 3)",
      "Month-end S&P 500 ≥10% below its 252-day high → SGOV 35%; ≥15% → SGOV 50% (equities cut pro rata). Redeploy on the first month-end close above the 10-month MA.",
      "Deploying 5% SGOV into a falling market did nothing; defending first and re-entering on trend confirmation cut the drawdown.",
      f"{primary_label}: Sharpe {num(M(T1O,primary_prefix,'Sharpe'))} vs baseline {num(M(BASE_CFG,primary_prefix,'Sharpe'))}, max DD {pct(M(T1O,primary_prefix,'MaxDD'))} vs {pct(M(BASE_CFG,primary_prefix,'MaxDD'))}; OOS Sharpe {num(M(T1O,'OOS','Sharpe'))} vs {num(base_oos)}. Original deploy rule: Sharpe {num(M(T1R,primary_prefix,'Sharpe'))}, max DD {pct(M(T1R,primary_prefix,'MaxDD'))}. GFC worst DD {pct(E('GFC',T1O,'worst_dd'))} vs {pct(E('GFC',BASE_CFG,'worst_dd'))}. Robustness: {s1_beat} of {len(s1) if s1 is not None else 'n/a'} defend/SMA sweep settings beat baseline in both IS and OOS. Full-history reference ({full_label}): T1 Sharpe {num(M(T1O,'FULL','Sharpe'))} vs baseline {num(M(BASE_CFG,'FULL','Sharpe'))}, max DD {pct(M(T1O,'FULL','MaxDD'))} vs {pct(M(BASE_CFG,'FULL','MaxDD'))}." + t1_txt),
     ("T4 · Tech valuation excess (priority 4)",
      "Tech/market price-to-book 10-yr z-score > 2 **and** the relative multiple up > 25% in 12 months (12-mo log change > ln 1.25 = 0.223) → trim growth sleeve 20% → 10% into QUAL. Restore when z < 0.5.",
      "Targets bubble-like tech re-ratings (e.g. 1999–2000) without trading on ordinary strength.",
      f"OOS Sharpe {num(M(T4O,'OOS','Sharpe'))} vs {num(base_oos)}, OOS max DD {pct(M(T4O,'OOS','MaxDD'))} vs {pct(M(BASE_CFG,'OOS','MaxDD'))}; {int(M(T4O,primary_prefix,'trig_events'))} state changes in {primary_label}. Sweep: {len(s4) if s4 is not None else 'n/a'} settings, OOS Sharpe range {num(s4['OOS_Sharpe'].min(),3)}–{num(s4['OOS_Sharpe'].max(),3)}." + t4_txt),
     ("T2 · Momentum reversal (priority 5)",
      "SPMO trails the S&P 500 three months in a row with cumulative shortfall ≥ 1.5% → shift 10 pts SPMO → QUAL for a fixed 6 months, then return to target.",
      "Limits momentum-crash damage while keeping the shift small, because momentum usually recovers.",
      f"{primary_label} Sharpe {num(M(T2O,primary_prefix,'Sharpe'),3)} vs baseline {num(M(BASE_CFG,primary_prefix,'Sharpe'),3)} (risk-neutral); original 17.5-pt/reversal-exit rule {num(M(T2R,primary_prefix,'Sharpe'),3)}. {len(s2) if s2 is not None else 'n/a'}-setting sweep (1965–2026) FULL Sharpe {num(s2['FULL_Sharpe'].min(),3)}–{num(s2['FULL_Sharpe'].max(),3)}." + t2_txt),
     ("T3 · Fundamental deterioration (priority 6)",
      "Per growth-sleeve name: act if ≥ 2 of 3 fail year over year (EPS −10%+, ROE −3 pts+, Debt/EBITDA +0.5×+), after a human confirms it is not a one-time item → halve the name into QUAL; all 3 fail → exit.",
      "Catches business deterioration that price rules miss; human gate avoids selling on accounting noise.",
      f"Not backtestable (≈4 years of free fundamentals). Latest snapshot: 2-of-3 (act, confirm first): {', '.join(act) or 'none'}; 1-of-3 (watch): {', '.join(watch) or 'none'}."),
    ]
    head = (f"# Section B rebalancing triggers: one-page summary\n\n"
            f"Wharton Global High School Investment Competition 2026–27 · client Laura Gao · Section B ($150,000, 2028–2033). "
            f"Generated {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} PT. Metrics source: **{msrc}**; time series: **{tssrc}**; decision log: **{dsrc}{" — " + p4_label if p4_label else ""}**.\n\n"
            f"**Combined optimized vs baseline ({primary_label}):** CAGR {pct(M(OPT_CFG,primary_prefix,'CAGR'))} vs {pct(M(BASE_CFG,primary_prefix,'CAGR'))} · vol {pct(M(OPT_CFG,primary_prefix,'Vol'))} vs {pct(M(BASE_CFG,primary_prefix,'Vol'))} · "
            f"Sharpe {num(M(OPT_CFG,primary_prefix,'Sharpe'))} vs {num(M(BASE_CFG,primary_prefix,'Sharpe'))} · max DD {pct(M(OPT_CFG,primary_prefix,'MaxDD'))} vs {pct(M(BASE_CFG,primary_prefix,'MaxDD'))} · "
            f"OOS (2000–) Sharpe {num(M(OPT_CFG,'OOS','Sharpe'))} vs {num(base_oos)}. "
            f"Full-history reference ({full_label}): CAGR {pct(M(OPT_CFG,'FULL','CAGR'))} vs {pct(M(BASE_CFG,'FULL','CAGR'))} · Sharpe {num(M(OPT_CFG,'FULL','Sharpe'))} vs {num(M(BASE_CFG,'FULL','Sharpe'))} · max DD {pct(M(OPT_CFG,'FULL','MaxDD'))} vs {pct(M(BASE_CFG,'FULL','MaxDD'))}. "
            f"Checker reproduction (Phase 5{', INTERIM' if a.phase5_interim else ''}): {V('combined', short=True)}; all triggers: {V('*', short=True) if validation is not None else P5}.\n\n"
            "Priority when several fire: T5 > T6 > T1 > T4 > T2 > T3. SGOV = max(glide, T1 tier). The checker recommends; a person approves.\n\n"
            f"The {primary_label} lead is the checker-validated part. Appendix charts (1965–2026, 2015–2026): {APPENDIX_NOTE}.\n\n"
            + replay_head
            + (f"> **Decision log is {p4_label}:** {len(p4ev)} Phase 4 runs, {int(p4ev['n_trades'].sum())} trade rows; approval status: {', '.join(sorted(set(';'.join(p4ev['approval_status']).split(';'))))}; executed: {', '.join(sorted(set(p4ev['executed'])))}. {"Simulated checker runs over history (replay), not decisions taken." if p4_label.startswith("historical replay") else "These are illustrative checker outputs, not decisions taken."}\n\n" if p4ev is not None and len(p4ev) else ""))
    rows = pd.DataFrame([dict(Trigger=t, Rule=r, Reason=w, **{"Backtest evidence": e},
                              **{"Checker reproduction (Phase 5)": V(t.split(" ")[0]), ("Fired in Phase 4 replay (historical simulation, not live)" if p4_label.startswith("historical replay") else "Fired in Phase 4 log (SAMPLE/FIXTURE, not live)" if p4_label.startswith("SAMPLE") else "Fired in live log (Phase 4)"): L(t.split(" ")[0])}) for t, r, w, e in trig])
    summary_md = head + md_table(rows) + "\n\nSources: " + ", ".join(f"`{l['path']}`" for l in S.log if l["source"] != "missing" and l.get("path")) + \
        ". Proxy data before ETFs exist (see Limits). Not personal investment advice.\n"
    open(f"{sm}/trigger_summary.md", "w").write(summary_md)
    open(f"{sm}/trigger_summary.html", "w").write(md_to_html(summary_md, "Trigger summary"))
    rows.to_csv(f"{ex}/trigger_summary.csv", index=False); sheets["trigger_summary"] = rows

    # ---------- 4. limits
    lim = f"""# Limits of the rebalancing checker evidence

Generated {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} PT from: metrics **{msrc}**, Monte Carlo **{t5src}**.

## Data
- **Proxies, not the real holdings, before the ETFs existed.** SPMO = French large-cap high-momentum portfolio until Nov 2015; QUAL = French large-cap high-profitability portfolio until Aug 2013; growth sleeve = French BusEq (tech) industry until Apr 1999, then QQQ, not the 11 chosen names; SGOV = 1-month T-bill, then BIL (Jul 2007) and SGOV (Jul 2020).
- **The real 11-name basket was picked with hindsight**, so its 2015–2026 returns are overstated (FIG only from Aug 2025, DUOL from Aug 2021).
{replay_lim}- **Trigger 3 is untested:** only about 4 years of free company fundamentals exist. GAAP EPS swings on one-time items, so the human gate is required. Current flags ({', '.join(act)}) have **not** had their causes reviewed.
- **Trigger 4 uses price-to-book, not P/E** (no free P/E history). The stock-level P/E rule is a watch list only.
- **Signals:** latest readings and the T2 hit rate come from {sig_tag} (`{sg['sig'].index[0]}`..`{sg['sig'].index[-1]}`, complete months only). Phase 1's T2 series starts {hit['start'] if hit else 'n/a'} (real SPMO vs SPY), so the T2 hit rate rests on {hit['n_signals'] if hit else 'n/a'} signal months, a much shorter sample than the 1965+ research proxy. Official T4 values lag ~1–2 months (French data); later months exist only as an XLK/SPY nowcast, which the checker does not act on. The research backtest engine itself still runs on the research signals, which match Phase 1 exactly over 1963-07..2026-09.
- **Month-end blind spot:** signals use month-end closes. Per `trigger-market-research.md`, the 2025 tariff selloff (S&P −18.9% peak to trough, Feb 19–Apr 8, 2025) never closed a month 10% below its high, so T1 did not fire; fast crashes such as 1987 can be caught late or missed.

## Look-ahead and overfitting
- Parameters were swept in-sample (1965-07..1999-12) and checked out-of-sample (2000-01..2026-09), choosing stable ranges rather than single best points. That reduces overfitting but cannot remove it: 61 years contain only about 8 major bear markets.
- Swept configurations: {len(sweep) - 1 if sweep is not None else 'n/a'} (plus the baseline) in the main sweep + {len(sweep1) if sweep1 is not None else 'n/a'} T1-defend settings. Every extra configuration tried raises the chance that the best one looks good by luck.
- T4 fired in only {int(M(T4O,primary_prefix,'trig_events'))} state changes in {primary_label} ({int(M(T4O,'FULL','trig_events'))} over {full_label}), so its evidence rests on a handful of episodes (mainly 1999–2000).
- Checker reproduction of these research numbers: {V('combined')}.

## Bull-market lag (the cost of defending)
- In the real-ETF window (2015-11..2026-09) the optimized set trailed the baseline by {pct(-lag_q)} CAGR a year with the QQQ proxy sleeve and {pct(-lag_b)} with the actual basket, for a smaller drawdown.
- V-shaped rebounds: 2009 momentum crash period return {pct(E('2009',OPT_CFG,'period_return'))} optimized vs {pct(E('2009',BASE_CFG,'period_return'))} baseline; COVID 2020 {pct(E('COVID',OPT_CFG,'period_return'))} vs {pct(E('COVID',BASE_CFG,'period_return'))}.
- Turnover in {primary_label} rises from {num(M(BASE_CFG,primary_prefix,'turnover'))} to {num(M(OPT_CFG,primary_prefix,'turnover'))} per year.

## Costs and taxes
- Trading cost is a flat 5 bps of dollars traded. Bid-ask spreads on the smaller sleeve names, and market impact in stressed months, could be higher.
- Taxes are ignored, as the case allows ("teams do not need to account for personal income taxes, capital gains taxes"). In a real taxable account the extra T1 turnover would realize gains.

## Regime risk
- The report leads with {primary_label}. The full-history reference is {full_label}; the real-ETF window (2015-11..2026-09) is an appendix view. Appendix windows: Research engine, reference window, not checker-validated; the 1996–now lead is the checker-validated part. Evidence is mostly from US large caps. A long, slow bear market with no clean recovery above the 10-month MA could keep SGOV at 35–50% while equities chop, or whipsaw it in and out.
- Momentum's behavior in sharp reversals (2009) is the main T2 risk; T2 is deliberately small.
- Trigger 5 execution: the January 2033 transfer is raised by selling down every overweight Section B holding proportionally, not SGOV first (approved deviation from the PRD, signed off by Claire Huang, Nov 29, 2026; PRD/README commit 4f37f65). The Monte Carlo models the transfer amount, not which holdings are sold to raise it. The replay ends in 2026 and contains no T5 event.
- Trigger 5 coverage: with Section B's support the reserve was funded in {pct(T5('historical',0.02,'no earmark'))} of resampled paths at a 2% reserve yield, but only {pct(T5('haircut',0.02,'no earmark'))} if equity returns are 3 pts/yr lower. A "≥95% certainty" target is **not** fully met under conservative assumptions; that is a Section A design question. The Monte Carlo resamples 2007–2026 blocks only and excludes Triggers 1–4.

## Appendix windows
- Lead charts (`charts/growth.png`, `drawdown.png`, `sgov_weight.png`) use the default window {primary_label}.
- **Appendix charts are Research engine, reference window, not checker-validated.** The 1996–now lead is the checker-validated part (Phase 5 time series and validation). The appendix is intentionally research-based: Phase 5 publishes only the 1996–now series.
- Full-history charts (1965-07..2026-09) and real-ETF charts (2015-11..2026-09) are written to `charts/appendix_full_1965-2026/` and `charts/appendix_etf_2015-2026/` unless `--no-appendix` is set.
- To make either window the lead, rerun with `--start 1965-07 --end 2026-09` or `--start 2015-11 --end 2026-09`.

## Competition constraints (case.txt, ips.txt)
- Contributions: $300,000 at the start of 2027 (Section A) and $150,000 at the start of 2028 (Section B); no other additions or withdrawals before 2033.
- Ten fixed $50,000 payments 2033–2042 must be funded **by the portfolio** with a high degree of certainty; no reliance on co-sponsors or grants. The team must define and justify that certainty level.
- Laura begins approaching co-sponsors in 2031 and needs a credible **range** for her 2033 facility contribution, which must not endanger the operating commitment (the reason for T6).
- WInS trading-period gains/losses must not be added to Laura's projections; these backtests are a policy test, not a projection of her actual balance.
- IPS: quarterly rebalancing for both sections; Section B additionally uses event-triggered rebalancing, and Section B covers Section A shortfalls. PRD guardrail: the checker never trades Section A; T5 (one transfer in January 2033) is the only link.
- Past results do not guarantee future results. These figures are competition research, not personal investment advice.
"""
    open(f"{sm}/limits.md", "w").write(lim); open(f"{sm}/limits.html", "w").write(md_to_html(lim, "Limits"))

    # ---------- provenance + xlsx
    prov = pd.DataFrame(S.log); write_table(prov, "provenance", "Input provenance", ex, sheets)
    with pd.ExcelWriter(f"{ex}/report_tables.xlsx", engine="openpyxl") as xw:
        for name, d in sheets.items():
            d.to_excel(xw, sheet_name=name, index=False)
            wsh = xw.sheets[name]
            for col in wsh.columns:
                wsh.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col[:50]) + 2))
    pend = sum(summary_md.count(p) for p in (P4, P5))
    print(json.dumps(dict(out=out, metrics=msrc, timeseries=tssrc, decision_log=dsrc, decision_log_rows=len(dlog),
                          charts=list(charts.values()), placeholders_in_summary=pend,
                          consistency_all_match=bool(chk["match_0.1pt"].all()) if len(chk) else None), indent=1))

if __name__ == "__main__":
    main()
