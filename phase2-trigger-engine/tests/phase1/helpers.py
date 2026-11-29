"""Synthetic frames for unit-testing the arithmetic only. These are NOT market data and never reach a snapshot."""
import numpy as np
import pandas as pd


def synth_prices(ticker="^GSPC", start="2020-01-01", end="2021-12-31", f=lambda i: 100 + i):
    dates = pd.bdate_range(start, end)
    v = np.array([f(i) for i in range(len(dates))], dtype=float)
    return pd.DataFrame({"date": dates, "ticker": ticker, "close": v, "adj_close": v, "volume": 0.0,
                         "source": "synthetic-test"})
