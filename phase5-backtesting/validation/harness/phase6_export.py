"""Write Phase 5 output in the Phase 6 input contract (/workspace/wharton/report/INPUT_SCHEMA.md).

results/<adapter>/phase6/  -> pass as `generate_report.py --phase5 <that dir>`
Files: metrics.csv, timeseries.csv, episodes.csv, etf_era.csv, glide.csv, t5_mc.csv, validation.csv.
Not written (Phase 6 falls back to research): t3_snapshot.csv, sweep_*.csv (not re-run by Phase 5).
"""
import os
import pandas as pd

CFG = {"baseline": "Baseline (quarterly rebalance only)", "t1_original": "T1 original (deploy SGOV, scaled 10-15%)",
       "t1_optimized": "T1 optimized (defensive tiers + SMA re-entry)", "t2_original": "T2 original (3 mo, shift 17.5 pts, exit on reversal)",
       "t2_optimized": "T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold)", "t4_original": "T4 original (z>2, trim 50%, exit z<1)",
       "t4_optimized": "T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5)", "original": "Combined original (T1+T2+T4)",
       "optimized": "Combined optimized (T1+T2+T4)"}
PER = {"headline_1996": "HEADLINE 1996-01..2026-09", "full_period": "FULL 1965-07..2026-09", "full_period_is": "IS 1965-07..1999-12", "oos_2000_2026": "OOS 2000-01..2026-09"}
EPN = {"e1973": "1973-74 bear (1973-01..1974-09)", "e1987": "1987 crash (1987-09..1987-12)", "edotcom": "Dot-com bust (2000-04..2002-09)",
       "egfc": "GFC (2007-11..2009-02)", "e2009mom": "2009 momentum crash (2009-03..2009-12)", "ecovid": "COVID crash+rebound (2020-02..2020-12)",
       "e2022": "2022 rate shock (2022-01..2022-12)", "e2018": "2018 Q4 selloff (2018-10..2019-06)", "e2025": "2025 tariff shock (2025-02..2025-09)"}
GEND = {"none": "none", "15-55-10-20": "E1 15/55/10/20 (v4 example)", "10-50-5-35": "E2 10/50/5/35 (cash-heavy)", "20-60-10-10": "E3 20/60/10/10 (equity-heavy)"}
GST = {"none": "-", "24": "2030.0 (month 24)", "33": "2030.75 (month 33)", "36": "2031.0 (month 36)"}

def export(out_dir, rep, cmp, adapter, runs):
    d = os.path.join(out_dir, "phase6"); os.makedirs(d, exist_ok=True)
    M = ("CAGR", "Vol", "Sharpe", "Sortino", "MaxDD", "Calmar", "turnover", "trig_events")
    rows = []
    for g, per in PER.items():
        for p, cn in CFG.items():
            if f"{g}.{p}.CAGR" in rep:
                rows.append(dict(config=cn, period=per, **{m: rep[f"{g}.{p}.{m}"] for m in M}))
    if rows: pd.DataFrame(rows).to_csv(f"{d}/metrics.csv", index=False)
    if runs:
        ts = []
        for p, r in runs.items():
            if p not in ("baseline", "original", "optimized"): continue
            w = r["weights"]
            for per, v in r["vals"].items():
                ts.append(dict(date=str(per), config=p, value=v, w_SPMO=w.loc[per, "MOM"], w_QUAL=w.loc[per, "QUAL"],
                               w_GROWTH=w.loc[per, "GRO"], w_SGOV=w.loc[per, "CASH"]))
        pd.DataFrame(ts).to_csv(f"{d}/timeseries.csv", index=False)
    ep = []
    for e, en in EPN.items():
        for p in ("baseline", "original", "optimized", "t1_optimized"):
            k = f"episodes.{e}.{p}.total_return"
            if k in rep:
                ep.append(dict(episode=en, config=CFG[p], sp500_tr=rep.get(f"episodes.{e}.sp500_tr.total_return"),
                               period_return=rep[k], worst_dd=rep[f"episodes.{e}.{p}.worst_dd"]))
    if ep: pd.DataFrame(ep).to_csv(f"{d}/episodes.csv", index=False)
    et = []
    for var, sl in (("etf_qqq", "growth=QQQ proxy"), ("etf_basket", "growth=actual 11-name basket")):
        for p, cn in (("baseline", "Baseline"), ("original", "Combined original"), ("optimized", "Combined optimized")):
            k = f"oos_etf_2015.{var}.{p}"
            if k + ".CAGR" in rep:
                et.append(dict(sleeve=sl, config=cn, **{m: rep[f"{k}.{m}"] for m in ("CAGR", "Vol", "Sharpe", "Sortino", "MaxDD", "Calmar", "events")}))
    if et: pd.DataFrame(et).to_csv(f"{d}/etf_era.csv", index=False)
    gl = {}
    for k, v in rep.items():
        if k.startswith("rolling_5y.") and k != "rolling_5y.n_windows":
            _, pol, end, st, m = k.split(".", 4) if k.count(".") == 4 else (None,) * 5
            if pol is None: continue
            key = (pol, end.replace("end_", ""), st.replace("start_", ""))
            gl.setdefault(key, {})[m] = v
    if gl:
        rows = [dict(triggers="no triggers" if pol == "baseline" else "optimized T1+T2+T4", glide_end=GEND[e], glide_start=GST[s],
                     n_windows=rep.get("rolling_5y.n_windows"), **ms) for (pol, e, s), ms in gl.items()]
        pd.DataFrame(rows).to_csv(f"{d}/glide.csv", index=False)
    t5 = {}
    for k, v in rep.items():
        if k.startswith("t5_mc.") and not k.startswith("t5_mc.stress"):
            parts = k.split(".")   # t5_mc.<sc>.y0.02.<pol>.<metric>  (y has a dot)
            sc, y, pol, m = parts[1], float(parts[2][1:] + "." + parts[3]), parts[4], parts[5]
            t5.setdefault((sc, y, pol), {})[m] = v
    if t5:
        rows = [dict(scenario="historical 2007-07..2026-09 bootstrap" if sc == "historical" else "haircut: equity returns -3%/yr",
                     reserve_yield=y, reserve=round(ms.pop("reserve")), policy="no earmark (transfer at 2033 only)" if pol == "transfer_2033"
                     else "T5 earmark (FR<0.95 & projected shortfall)", **ms) for (sc, y, pol), ms in t5.items()]
        pd.DataFrame(rows).to_csv(f"{d}/t5_mc.csv", index=False)
    V = [("combined", "headline_1996.optimized.CAGR"), ("combined", "headline_1996.optimized.Sharpe"), ("combined", "headline_1996.optimized.MaxDD"),
         ("combined", "headline_1996.baseline.CAGR"), ("combined", "headline_1996.baseline.Sharpe"), ("combined", "headline_1996.baseline.MaxDD"),
         ("combined", "full_period.optimized.CAGR"), ("combined", "full_period.optimized.Sharpe"), ("combined", "full_period.optimized.MaxDD"),
         ("combined", "oos_2000_2026.optimized.Sharpe"), ("combined", "oos_2000_2026.optimized.MaxDD"),
         ("combined", "oos_etf_2015.etf_qqq.optimized.Sharpe"),
         ("T1", "full_period.t1_optimized.Sharpe"), ("T1", "full_period.t1_optimized.MaxDD"), ("T1", "episode_trades.egfc.t1_on"), ("T1", "episode_trades.egfc.t1_off"),
         ("T2", "full_period.t2_optimized.Sharpe"), ("T2", "full_period.t2_optimized.MaxDD"),
         ("T4", "full_period.t4_optimized.Sharpe"), ("T4", "oos_2000_2026.t4_optimized.Sharpe"), ("T4", "episode_trades.edotcom.t4_on"),
         ("T5", "t5_mc.historical.y0.02.transfer_2033.P_funded_with_B"), ("T5", "t5_mc.haircut.y0.02.transfer_2033.P_funded_with_B"),
         ("T6", "rolling_5y.optimized.end_10-50-5-35.start_33.Median"), ("T6", "rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_IQR"),
         ("T6", "rolling_5y.optimized.end_10-50-5-35.start_33.P5")]
    c = cmp.set_index("id"); rows = []
    for trig, i in V:
        if i in c.index and c.loc[i, "status"] in ("PASS", "FAIL"):
            r = c.loc[i]
            rows.append(dict(trigger=trig, metric=i, research_value=r.target, checker_value=r.reproduced, pass_=r.status == "PASS",
                             tolerance=r.tol, source=r.source, adapter=adapter))
    if rows: pd.DataFrame(rows).rename(columns={"pass_": "pass"}).to_csv(f"{d}/validation.csv", index=False)
