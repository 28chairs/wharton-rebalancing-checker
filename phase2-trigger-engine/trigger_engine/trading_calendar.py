"""run_date rule: the next NYSE trading day after the data date.

Rule = weekdays minus the standard NYSE full-day holidays, computed by rule
(no network, no data file): New Year's Day, MLK Day, Presidents' Day, Good
Friday, Memorial Day, Juneteenth, Independence Day, Labor Day, Thanksgiving,
Christmas. Saturday holidays are observed on Friday and Sunday holidays on
Monday, except that NYSE does not close on Friday Dec 31 for a Saturday New
Year's Day. Unscheduled closures (e.g. national days of mourning) are not
known in advance; pass run_date explicitly in CheckerInputs to override.
"""
from __future__ import annotations

import datetime as dt
from functools import lru_cache

D = dt.date


def _easter(y: int) -> dt.date:          # Anonymous Gregorian algorithm
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return D(y, month, day)


def _nth_weekday(y, m, weekday, n):
    d = D(y, m, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_weekday(y, m, weekday):
    d = D(y, m + 1, 1) - dt.timedelta(days=1) if m < 12 else D(y, 12, 31)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: dt.date):
    if d.weekday() == 5:
        return d - dt.timedelta(days=1)
    if d.weekday() == 6:
        return d + dt.timedelta(days=1)
    return d


@lru_cache(maxsize=None)
def nyse_holidays(y: int) -> frozenset:
    hs = set()
    ny = D(y, 1, 1)
    if ny.weekday() != 5:                 # Saturday New Year's: no Friday closure
        hs.add(_observed(ny))
    hs.add(_nth_weekday(y, 1, 0, 3))      # MLK Day
    hs.add(_nth_weekday(y, 2, 0, 3))      # Presidents' Day
    hs.add(_easter(y) - dt.timedelta(days=2))   # Good Friday
    hs.add(_last_weekday(y, 5, 0))        # Memorial Day
    if y >= 2022:
        hs.add(_observed(D(y, 6, 19)))    # Juneteenth
    hs.add(_observed(D(y, 7, 4)))
    hs.add(_nth_weekday(y, 9, 0, 1))      # Labor Day
    hs.add(_nth_weekday(y, 11, 3, 4))     # Thanksgiving
    hs.add(_observed(D(y, 12, 25)))
    return frozenset(hs)


def is_trading_day(d: dt.date) -> bool:
    return d.weekday() < 5 and d not in nyse_holidays(d.year)


def next_trading_day(d: dt.date) -> dt.date:
    n = d + dt.timedelta(days=1)
    while not is_trading_day(n):
        n += dt.timedelta(days=1)
    return n


def trading_days_after(start: dt.date, end: dt.date) -> int:
    """Number of trading days d with start < d <= end (0 if end <= start)."""
    n, d = 0, start + dt.timedelta(days=1)
    while d <= end:
        if is_trading_day(d):
            n += 1
        d += dt.timedelta(days=1)
    return n
