"""Stale / missing / gap / NaN checks on prices and monthly series. Returns structured warnings."""
from __future__ import annotations
import datetime as dt
import numpy as np
import pandas as pd

from . import config
from .warnings_ import Warning_


def business_days_old(last: dt.date, run_date: dt.date) -> int:
    """Weekdays strictly after `last` and strictly before `run_date` (a Friday close read on Sunday or Monday = 0)."""
    if run_date <= last:
        return 0
    return int(np.busday_count(last + dt.timedelta(days=1), run_date))


def check_prices(prices: pd.DataFrame, run_date: dt.date, tickers=None) -> list[Warning_]:
    tickers = tickers or config.PRICE_TICKERS
    w = []
    cal = pd.DatetimeIndex(sorted(prices.date.unique())) if len(prices) else pd.DatetimeIndex([])
    for t in tickers:
        sev = "warn" if t in config.OPTIONAL_TICKERS else "error"
        trig = config.TICKER_TRIGGERS.get(t, [])
        g = prices[prices.ticker == t].sort_values("date")
        if g.empty:
            w.append(Warning_("MISSING_TICKER", sev, "prices", f"{t}: no price data at all", ticker=t, triggers=trig))
            continue
        last = g.date.max().date()
        age = business_days_old(last, run_date)
        if age > config.STALE_PRICE_BDAYS:
            w.append(Warning_("STALE", sev, "prices",
                              f"{t} last close {last} is {age} business days old (threshold {config.STALE_PRICE_BDAYS})",
                              ticker=t, triggers=trig, last_date=str(last),
                              detail={"age_business_days": age, "threshold": config.STALE_PRICE_BDAYS}))
        recent = g[g.date >= pd.Timestamp(run_date) - pd.DateOffset(years=config.GAP_LOOKBACK_YEARS)]
        gaps = recent.date.diff().dt.days
        big = recent[gaps > config.GAP_CALENDAR_DAYS]
        for i in big.index:
            prev = recent.date.loc[:i].iloc[-2].date()
            w.append(Warning_("GAP", "warn", "prices",
                              f"{t}: {gaps[i]:.0f}-day gap between {prev} and {recent.date[i].date()}",
                              ticker=t, triggers=trig, last_date=str(last),
                              detail={"from": str(prev), "to": str(recent.date[i].date()), "days": int(gaps[i])}))
        # NaN / missing days inside the ticker's live range, over the last N trading days of the joint calendar
        col = "close" if g.close.notna().any() else "adj_close"
        s = g.set_index("date")[col]
        span = cal[(cal >= s.index.min()) & (cal <= s.index.max())][-config.NAN_LOOKBACK_ROWS:]
        miss = span.difference(s.dropna().index)
        if len(miss):
            w.append(Warning_("NAN", "warn", "prices",
                              f"{t}: {len(miss)} missing/NaN {col} value(s) in the last {len(span)} trading days",
                              ticker=t, triggers=trig, last_date=str(last),
                              detail={"column": col, "count": int(len(miss)),
                                      "dates": [str(d.date()) for d in miss[:20]]}))
        if g.close.isna().all():
            w.append(Warning_("NAN", sev if t == "^GSPC" else "warn", "prices",
                              f"{t}: no raw close (adjusted only); 52-week high / SMA not computed",
                              ticker=t, triggers=trig, last_date=str(last)))
    return w


def check_monthly(monthly: pd.DataFrame) -> list[Warning_]:
    w = []
    m = monthly[monthly.month_complete.astype(bool)]
    spx = m[m.ticker == "^GSPC"].sort_values("month")
    if spx.empty or pd.isna(spx.sma10.iloc[-1]) or pd.isna(spx.high_52w.iloc[-1]):
        w.append(Warning_("INSUFFICIENT_HISTORY", "error", "monthly",
                          "^GSPC: latest complete month lacks 52-week high or 10-month MA",
                          ticker="^GSPC", triggers=["T1"],
                          last_date=None if spx.empty else spx.month.iloc[-1]))
    for t in ("SPMO", "SPY"):
        r = m[m.ticker == t].sort_values("month").tail(3)
        if len(r) < 3 or r.ret_m.isna().any():
            w.append(Warning_("INSUFFICIENT_HISTORY", "error", "monthly",
                              f"{t}: fewer than 3 complete monthly returns", ticker=t, triggers=["T2"],
                              last_date=None if r.empty else r.month.iloc[-1]))
    return w


def check_tech_pb(tech: pd.DataFrame, run_date: dt.date) -> list[Warning_]:
    fr = tech[tech.source == "french"]
    if fr.empty:
        return [Warning_("MISSING_TICKER", "error", "tech_pb", "no French tech P/B series", triggers=["T4"])]
    last = pd.Period(fr.month.iloc[-1], "M")
    last_complete = pd.Period(run_date, "M") - 1
    lag = (last_complete - last).n
    w = []
    if lag > config.STALE_TECHPB_MONTHS:
        w.append(Warning_("STALE", "error", "tech_pb",
                          f"last French month {last} is {lag} months behind the last complete month {last_complete}",
                          triggers=["T4"], last_date=str(last),
                          detail={"lag_months": lag, "threshold": config.STALE_TECHPB_MONTHS}))
    if pd.isna(fr.z_10y.iloc[-1]) or pd.isna(fr.chg_12m.iloc[-1]):
        w.append(Warning_("NAN", "error", "tech_pb", "latest z-score or 12-month change is empty",
                          triggers=["T4"], last_date=str(last)))
    return w
