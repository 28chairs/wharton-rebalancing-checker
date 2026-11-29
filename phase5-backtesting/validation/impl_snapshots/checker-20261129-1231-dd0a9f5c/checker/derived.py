"""Month-end series, 52-week high / distance, 10-month moving average (schema.MONTHLY)."""
from __future__ import annotations
import datetime as dt
import numpy as np
import pandas as pd

from . import config
from .schema import MONTHLY


def monthly_table(prices: pd.DataFrame, run_date: dt.date) -> pd.DataFrame:
    rows = []
    for t, g in prices.groupby("ticker", sort=True):
        g = g.sort_values("date").set_index("date")
        close = g["close"]
        hi = close.dropna().rolling(config.HIGH_52W_DAYS, min_periods=config.HIGH_52W_MIN_DAYS).max()
        g = g.assign(high_52w=hi.reindex(g.index))
        g["month"] = g.index.to_period("M")
        me = g.reset_index().groupby("month").tail(1).set_index("month")  # last trading row of month
        me = me.sort_index()
        prev_ok = pd.Series(me.index, index=me.index).diff().apply(
            lambda x: getattr(x, "n", None) == 1)
        ret = me["adj_close"] / me["adj_close"].shift(1) - 1
        ret[~prev_ok] = np.nan  # never compute a "monthly" return across a missing month
        sma = me["close"].rolling(config.SMA_MONTHS, min_periods=config.SMA_MONTHS).mean()
        month_end = me.index.to_timestamp(how="end").date
        out = pd.DataFrame({
            "month": me.index.astype(str), "ticker": t,
            "asof_date": me["date"].dt.date.astype(str),
            "month_complete": [m < run_date for m in month_end],
            "close": me["close"], "adj_close": me["adj_close"], "ret_m": ret,
            "high_52w": me["high_52w"],
            "dist_52w_high": me["close"] / me["high_52w"] - 1,
            "sma10": sma,
        })
        out["above_sma10"] = np.where(out.sma10.isna() | out.close.isna(), None, out.close > out.sma10)
        rows.append(out)
    if not rows:
        return pd.DataFrame(columns=MONTHLY)
    m = pd.concat(rows, ignore_index=True)[MONTHLY]
    return m.sort_values(["month", "ticker"]).reset_index(drop=True)
