import datetime as dt
import numpy as np
import pandas as pd
from checker.derived import monthly_table
from helpers import synth_prices


def test_month_end_high_sma_and_completeness():
    p = synth_prices(f=lambda i: 100 + i)            # strictly rising
    m = monthly_table(p, dt.date(2021, 12, 15)).set_index("month")
    assert m.loc["2021-11", "month_complete"] and not m.loc["2021-12", "month_complete"]
    r = m.loc["2021-06"]
    assert r.asof_date == "2021-06-30"
    assert r.high_52w == r.close and r.dist_52w_high == 0       # rising -> at the high
    closes = m.close.loc["2020-09":"2021-06"]
    assert np.isclose(r.sma10, closes.mean())
    assert pd.isna(m.loc["2020-09", "sma10"]) and pd.notna(m.loc["2020-10", "sma10"])  # needs 10 months
    assert pd.isna(m.loc["2020-05", "high_52w"])                 # < 200 trading days of history
    assert np.isclose(m.loc["2021-06", "ret_m"], m.loc["2021-06", "adj_close"] / m.loc["2021-05", "adj_close"] - 1)


def test_drawdown_sign_and_no_return_across_missing_month():
    p = synth_prices(f=lambda i: 200 - 0.2 * i)      # falling
    p = p[~p.date.dt.strftime("%Y-%m").eq("2021-03")]  # drop a whole month
    m = monthly_table(p, dt.date(2022, 1, 5)).set_index("month")
    assert "2021-03" not in m.index
    assert pd.isna(m.loc["2021-04", "ret_m"])          # never span a gap
    assert m.loc["2021-06", "dist_52w_high"] < 0
    assert m.loc["2021-06", "above_sma10"] is False or m.loc["2021-06", "above_sma10"] == False
