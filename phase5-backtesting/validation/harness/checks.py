"""Phase 5 checks. Each returns {target_id: reproduced_value}; ids match reference_targets.json."""
import numpy as np, pandas as pd
from .replay import metrics
from .adapters import NotProvided
from .mc import run_mc

PERIODS = {"headline_1996": ("1996-01", "2026-09"), "full_period": ("1965-07", "2026-09"), "full_period_is": ("1965-07", "1999-12"), "oos_2000_2026": ("2000-01", "2026-09")}
MAIN_POLICIES = ["baseline", "t1_original", "t1_optimized", "t2_original", "t2_optimized", "t4_original", "t4_optimized", "original", "optimized"]

def _sup(ad, p):
    return getattr(ad, "supports", lambda _p: True)(p)

def _m(r, rf):
    m = metrics(r["rets"], rf); m["turnover"] = r["turnover"]; m["trig_events"] = r["events"]; m["events"] = r["events"]
    return m

def full_period(ad, inp):
    out = {}; out["_headline_runs"] = {}
    for g, (a, b) in PERIODS.items():
        for p in MAIN_POLICIES:
            if not _sup(ad, p): continue
            r = ad.run(inp, p, a, b)
            if g == "headline_1996": out["_headline_runs"][p] = r
            m = _m(r, inp.df["RF"])
            for k in ("CAGR", "Vol", "Sharpe", "Sortino", "MaxDD", "Calmar", "turnover", "trig_events"):
                out[f"{g}.{p}.{k}"] = m[k]
    for p in ("optimized", "baseline"):
        for k in ("CAGR", "Sharpe", "MaxDD"):
            if f"full_period.{p}.{k}" in out: out[f"prd.{p}.{k}"] = out[f"full_period.{p}.{k}"]
    return out

def oos_etf(ad, inp):
    out = {}
    for var in ("etf_qqq", "etf_basket"):
        for p in ("baseline", "original", "optimized"):
            if not _sup(ad, p): continue
            m = _m(ad.run(inp, p, "2015-11", "2026-09", variant=var), inp.df["RF"])
            for k in ("CAGR", "Vol", "Sharpe", "Sortino", "MaxDD", "Calmar", "events"):
                out[f"oos_etf_2015.{var}.{p}.{k}"] = m[k]
    return out

# Episode windows = the doc's Section B windows (also results1.py E)
EPIS = {"e1973": ("1973-01", "1974-09"), "e1987": ("1987-09", "1987-12"), "edotcom": ("2000-04", "2002-09"),
        "egfc": ("2007-11", "2009-02"), "e2009mom": ("2009-03", "2009-12"), "ecovid": ("2020-02", "2020-12"),
        "e2022": ("2022-01", "2022-12"), "e2018": ("2018-10", "2019-06"), "e2025": ("2025-02", "2025-09")}
# S&P peak / trough months from the research doc episode headers (used to search for T1 on/off, as research.py does)
PEAK_TROUGH = {"e1973": ("1973-01", "1974-10"), "e1987": ("1987-08", "1987-12"), "edotcom": ("2000-03", "2002-10"),
               "egfc": ("2007-10", "2009-03"), "ecovid": ("2020-02", "2020-03"), "e2022": ("2022-01", "2022-10"),
               "e2018": ("2018-09", "2018-12"), "e2025": ("2025-02", "2025-04")}

def episodes(ad, inp):
    out = {}; runs = {p: ad.run(inp, p, "1965-07", "2026-09") for p in ("baseline", "original", "optimized", "t1_optimized") if _sup(ad, p)}
    for e, (a, b) in EPIS.items():
        out[f"episodes.{e}.sp500_tr.total_return"] = (1 + inp.df["MKT"].loc[a:b]).prod() - 1
        for p, r in runs.items():
            w = (1 + r["rets"].loc[a:b]).cumprod()
            out[f"episodes.{e}.{p}.total_return"] = w.iloc[-1] - 1
            out[f"episodes.{e}.{p}.worst_dd"] = (w / np.maximum.accumulate(np.r_[1.0, w.values])[1:] - 1).min()
    W = runs["optimized"]["weights"]
    for e, (pk, tr) in PEAK_TROUGH.items():
        win = W.loc[pd.Period(pk, "M"):pd.Period(tr, "M") + 14, "CASH"]; on = win[win > 0.06]
        out[f"episode_trades.{e}.t1_on"] = str(on.index.min()) if len(on) else "never"
        if len(on):
            after = W.loc[on.index.min():, "CASH"]; off = after[after <= 0.06]
            out[f"episode_trades.{e}.t1_off"] = str(off.index.min()) if len(off) else "never"
    eq = W[["MOM", "QUAL", "GRO"]].sum(axis=1); t4 = (W["GRO"] / eq) < 0.15 / 0.95   # trimmed 10/95 vs normal 20/95
    t4w = t4.loc["1998-01":"2001-12"]; on = t4w[t4w]
    out["episode_trades.edotcom.t4_on"] = str(on.index.min()) if len(on) else "never"
    if len(on):
        seg = t4.loc[on.index.min():]; first_off = seg[~seg].index.min()
        out["episode_trades.edotcom.t4_off"] = str(first_off)
    out["_trade_log_optimized"] = W   # exported for the report
    out["_runs"] = runs
    return out

def episode_data(ad, inp, targets):
    out = {}
    for t in targets:
        if t["group"] != "episode_data": continue
        a, b = t["window"]; s = inp.series(t["series"]).loc[a:b]
        out[t["id"]] = (1 + s).prod() - 1
    return out

def rolling(ad, inp, targets):
    out = {}; idx = inp.df.index
    starts = [p for p in idx if p >= pd.Period("1965-07", "M") and p + 60 <= idx[-1]]
    out["rolling_5y.n_windows"] = len(starts)
    cfgs = {}
    for t in targets:
        if t["group"] == "rolling_5y" and "window_cfg" in t:
            c = t["window_cfg"]; key = t["id"].rsplit(".", 1)[0]; cfgs[key] = c
    for key, c in cfgs.items():
        if not _sup(ad, c["policy"]): continue
        glide = dict(end=c["glide_end"], start_month=c["glide_start_month"], end_month=60) if c["glide_end"] else None
        tw, seg = [], []
        for st in starts:
            v = ad.run(inp, c["policy"], st, None, months=60, glide=glide)["vals"].values
            tw.append(v[-1]); seg.append(v[-1] / v[35])
        tw = np.array(tw) * 150000; seg = np.array(seg)
        q = np.percentile(tw, [5, 50, 95])
        out.update({f"{key}.P5": q[0], f"{key}.Median": q[1], f"{key}.P95": q[2], f"{key}.Mean": tw.mean(),
                    f"{key}.P_loss": (tw < 150000).mean(), f"{key}.seg31_33_P5": np.percentile(seg, 5) - 1,
                    f"{key}.seg31_33_IQR": np.percentile(seg, 75) - np.percentile(seg, 25)})
    return out

def t5(ad, inp):
    try:
        ad.glide_weights(0); ad.t5_transfer(1.0, 1.0, 2.0)
    except NotProvided:
        return {"_skipped": "implementation does not expose glide_weights/t5_transfer"}
    return run_mc(ad, inp)
