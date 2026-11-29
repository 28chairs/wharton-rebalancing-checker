"""Monthly signals: one row per month end, the trigger inputs Phase 2 (Nova) and Phase 6 (report) read.

Column names follow report/INPUT_SCHEMA.md (t1_*, t2_*, t4_*) and the research `signals()` frame
(DD, SMA10, X, RELPB_Z, RELPB_D12); Nova's trigger_engine/inputs.py names are added where the report
has none (sp500_52w_high, rel_pb, rel_pb_12m_ago, spmo_return, sp500_return). See DATA_FORMATS.md.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from .schema import SIGNALS_MONTHLY


def _num(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x) else round(float(x), 6)


def build_signals(monthly: pd.DataFrame, tech: pd.DataFrame) -> pd.DataFrame:
    spx = monthly[monthly.ticker == "^GSPC"].set_index("month")
    spmo = monthly[monthly.ticker == "SPMO"].set_index("month")
    spy = monthly[monthly.ticker == "SPY"].set_index("month")
    months = sorted(set(spx.index) | set(spmo.index) | set(spy.index))
    s = pd.DataFrame(index=pd.Index(months, name="month"))
    s["asof_date"] = spx.asof_date.reindex(s.index)
    s["month_complete"] = spx.month_complete.reindex(s.index)
    for src in (spmo, spy):  # months without ^GSPC (shouldn't happen) still get a date/flag
        s["asof_date"] = s.asof_date.fillna(src.asof_date.reindex(s.index))
        s["month_complete"] = s.month_complete.fillna(src.month_complete.reindex(s.index))
    s["t1_sp500_close"] = spx.close.reindex(s.index)
    s["sp500_52w_high"] = spx.high_52w.reindex(s.index)
    s["t1_sp500_dd"] = 1 - s.t1_sp500_close / s.sp500_52w_high          # positive: 0.10 = 10% below high
    s["t1_sma10"] = spx.sma10.reindex(s.index)
    above = s.t1_sp500_close > s.t1_sma10
    s["sp500_above_sma10"] = above.where(s.t1_sma10.notna() & s.t1_sp500_close.notna())
    s["spmo_return"] = spmo.ret_m.reindex(s.index)
    s["sp500_return"] = spy.ret_m.reindex(s.index)                       # SPY total return (research convention)
    s["t2_spmo_minus_spx_month"] = s.spmo_return - s.sp500_return
    t = tech.set_index("month")
    fr = t[t.source == "french"]; nc = t[t.source != "french"]
    s["rel_pb"] = fr.rel_pb.reindex(s.index)
    lag = fr.rel_pb.copy(); lag.index = [str(pd.Period(m, "M") + 12) for m in lag.index]
    s["rel_pb_12m_ago"] = lag.reindex(s.index)
    s["t4_relpb_z"] = fr.z_10y.reindex(s.index)
    s["t4_relpb_d12"] = fr.chg_12m_log.reindex(s.index)
    zl = fr.z_10y.copy(); zl.index = [str(pd.Period(m, "M") + 12) for m in zl.index]
    s["t4_relpb_z_d12"] = s.t4_relpb_z - zl.reindex(s.index)
    s["t4_relpb_z_nowcast"] = nc.z_10y.reindex(s.index)
    s["t4_relpb_d12_nowcast"] = nc.chg_12m_log.reindex(s.index)
    s = s.reset_index()
    s["month_complete"] = s.month_complete.astype(bool)
    return s[SIGNALS_MONTHLY]


def latest_json(sig: pd.DataFrame) -> dict:
    out = {}
    comp = sig[sig.month_complete]
    if len(comp):
        r = comp.iloc[-1]
        out["latest_complete_month"] = {c: (_num(r[c]) if c not in ("month", "asof_date", "month_complete", "sp500_above_sma10")
                                            else (None if pd.isna(r[c]) else (bool(r[c]) if c in ("month_complete", "sp500_above_sma10") else r[c])))
                                        for c in SIGNALS_MONTHLY}
    part = sig[~sig.month_complete]
    if len(part):
        r = part.iloc[-1]
        out["current_partial_month"] = {"month": r.month, "asof_date": r.asof_date,
                                        "t1_sp500_close": _num(r.t1_sp500_close), "t1_sp500_dd": _num(r.t1_sp500_dd),
                                        "t1_sma10": _num(r.t1_sma10)}
    f = sig.dropna(subset=["t4_relpb_z"])
    if len(f):
        r = f.iloc[-1]
        out["t4_latest_french"] = {"month": r.month, "t4_relpb_z": _num(r.t4_relpb_z),
                                   "t4_relpb_d12": _num(r.t4_relpb_d12), "t4_relpb_z_d12": _num(r.t4_relpb_z_d12),
                                   "rel_pb": _num(r.rel_pb), "rel_pb_12m_ago": _num(r.rel_pb_12m_ago)}
    x = comp.dropna(subset=["t2_spmo_minus_spx_month"]).tail(3)
    out["t2_last3_complete"] = {r.month: _num(r.t2_spmo_minus_spx_month) for r in x.itertuples()}
    return out
