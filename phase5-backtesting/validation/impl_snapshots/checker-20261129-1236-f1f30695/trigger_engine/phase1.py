"""Adapter: Phase 1 files (DATA_FORMATS.md v1.1) -> CheckerInputs.

Reads checker/store/signals_monthly.csv (+ signals_latest.json) and, if given,
snapshots/<date>/t3_inputs.csv. No values are filled in: a blank cell stays
None and the matching trigger is skipped with a logged reason.

Units (DATA_FORMATS.md): t1_sp500_dd is a POSITIVE drawdown; t4_relpb_d12 is a
LOG change; returns are decimals; ROE is a decimal. T4 uses the French columns
only (never the *_nowcast columns): the latest French month at or before the run month
is used, and the engine skips T4 when it is more than the configured months behind.
"""
from __future__ import annotations

import calendar
import csv
import datetime as dt
import json
from pathlib import Path
from typing import Dict, Mapping, Optional

from .inputs import (CheckerInputs, FundamentalsInput, HoldingsInputs, MarketInputs, MomentumInputs,
                     TechValuationInputs)

STORE = Path(__file__).resolve().parent.parent / "store"


def _f(v) -> Optional[float]:
    if v is None or v == "":
        return None
    return float(v)


def _b(v) -> Optional[bool]:
    if v in (None, ""):
        return None
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("true", "1", "yes")


def _d(v) -> Optional[dt.date]:
    return dt.date.fromisoformat(v) if v else None


def month_end(month: str) -> dt.date:
    y, m = map(int, month.split("-"))
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def load_signals_monthly(path: Path | str = STORE / "signals_monthly.csv") -> Dict[str, dict]:
    with open(path, newline="") as fh:
        return {r["month"]: r for r in csv.DictReader(fh)}


def load_t3_inputs(path: Path | str):
    """Return (annual, quarterly_yoy) mappings of ticker -> FundamentalsInput."""
    annual, quarterly = {}, {}
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            fi = FundamentalsInput(_f(r.get("eps")), _f(r.get("eps_prior")), _f(r.get("roe")), _f(r.get("roe_prior")),
                                   _f(r.get("debt_ebitda")), _f(r.get("debt_ebitda_prior")), _d(r.get("period_end")),
                                   r.get("basis", "annual"), _d(r.get("filing_date")),
                                   r.get("filing_form") or None)
            (annual if fi.basis == "annual" else quarterly)[r["ticker"]] = fi
    return annual, quarterly


def inputs_for_month(month: str, rows: Mapping[str, dict], t3_csv: Optional[Path | str] = None,
                     holdings: Optional[HoldingsInputs] = None, t3_reviews: Optional[dict] = None,
                     momentum_months: int = 3) -> CheckerInputs:
    if month not in rows:
        raise KeyError(f"month {month} not in signals_monthly")
    r = rows[month]
    complete = bool(_b(r.get("month_complete")))
    market = MarketInputs(_f(r.get("t1_sp500_close")), _f(r.get("sp500_52w_high")), _f(r.get("t1_sma10")),
                          _d(r.get("asof_date")), _f(r.get("t1_sp500_dd")))
    months = sorted(m for m in rows if m <= month)[-momentum_months:]
    mom_rows = [rows[m] for m in months]
    momentum = MomentumInputs([_f(x.get("spmo_return")) for x in mom_rows],
                              [_f(x.get("sp500_return")) for x in mom_rows], months)
    # T4: latest French month at or before `month` (never the nowcast columns). Its own
    # month-end is the asof_date, so the engine's French staleness limit applies.
    french = [m for m in sorted(rows) if m <= month and _f(rows[m].get("t4_relpb_z")) is not None]
    if french:
        fr = rows[french[-1]]
        tech = TechValuationInputs(_f(fr.get("t4_relpb_z")), _f(fr.get("rel_pb")), _f(fr.get("rel_pb_12m_ago")),
                                   month_end(french[-1]), _f(fr.get("t4_relpb_d12")))
    else:
        tech = TechValuationInputs(None, asof_date=month_end(month))
    annual = quarterly = None
    if t3_csv:
        annual, quarterly = load_t3_inputs(t3_csv)
    return CheckerInputs(as_of=month_end(month), month_complete=complete, market=market, momentum=momentum,
                         fundamentals=annual, fundamentals_quarterly=quarterly, t3_reviews=dict(t3_reviews or {}),
                         tech=tech, holdings=holdings)


def inputs_from_store(store: Path | str = STORE, t3_csv: Optional[Path | str] = None,
                      holdings: Optional[HoldingsInputs] = None) -> CheckerInputs:
    """Latest COMPLETE month from signals_latest.json, with history from signals_monthly.csv."""
    store = Path(store)
    latest = json.loads((store / "signals_latest.json").read_text())
    month = latest["latest_complete_month"]["month"]
    return inputs_for_month(month, load_signals_monthly(store / "signals_monthly.csv"), t3_csv, holdings)
