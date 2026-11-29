"""Date convention (coordinator decision, 2026-11-29).

  asof_date : the data date, i.e. the month-end / quarter-end close the triggers were
              computed on (e.g. 2030-12-31). Same meaning as Phase 2 EngineResult.as_of and
              Phase 4's data_timestamp (date part).
  run_date  : the next trading day, when trades are recommended (e.g. 2031-01-02). Same
              meaning as Phase 4 RunInput.run_date.

The glide step is keyed off asof_date like this: the step is the one for the calendar
quarter of the *trading day after* asof_date, approximated as asof_date + 1 calendar day.
A quarter-end asof therefore yields the NEXT quarter's step (asof 2030-12-31 -> the 2031Q1
step 2/10), which keeps every trade date on exactly the mix it had before this change.
Only the quarter of that day matters, so weekends and holidays don't change the result.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional


def to_date(v) -> Optional[date]:
    if v is None or isinstance(v, date):
        return v
    s = str(v)
    return date.fromisoformat(s[:10])  # also accepts an ISO datetime such as data_timestamp


def quarter(d: date) -> tuple:
    return (d.year, (d.month - 1) // 3 + 1)


def implied_trade_date(asof_date: date) -> date:
    """Calendar day after the data date; stands in for the next trading day when run_date
    is not supplied. Only its quarter/month are used."""
    return asof_date + timedelta(days=1)


def resolve_trade_date(asof_date: Optional[date], run_date: Optional[date]) -> date:
    """The date whose quarter/month drive T6 and the T5 gate.

    run_date given -> run_date (checked against asof_date when both are given).
    only asof_date -> asof_date + 1 day.
    Raises when neither is given, or when run_date is not after asof_date, or when
    run_date falls in a different quarter than the day after asof_date (the two dates
    would then give different glide steps; we refuse rather than guess)."""
    if asof_date is None and run_date is None:
        raise ValueError("need asof_date (data date) and/or run_date (trade date)")
    if run_date is None:
        return implied_trade_date(asof_date)
    if asof_date is not None:
        if run_date <= asof_date:
            raise ValueError(f"run_date {run_date} must be after asof_date {asof_date}")
        nxt = implied_trade_date(asof_date)
        if quarter(run_date) != quarter(nxt):
            raise ValueError(f"run_date {run_date} is in {quarter(run_date)} but the day after asof_date "
                             f"{asof_date} is in {quarter(nxt)}; the glide step would differ. "
                             "Stale data or a wrong date; not guessing.")
    return run_date
