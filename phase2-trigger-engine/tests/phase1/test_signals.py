import datetime as dt
import json
import sys
import numpy as np
import pandas as pd
import pytest
from checker import config
from checker.derived import monthly_table
from checker.schema import SIGNALS_MONTHLY
from checker.signals import build_signals, latest_json
from helpers import synth_prices

SIG = config.STORE.parent / "signals_monthly.csv"
LATEST = config.STORE.parent / "signals_latest.json"


def test_build_signals_synthetic():
    p = pd.concat([synth_prices("^GSPC", f=lambda i: 100 + i), synth_prices("SPY", f=lambda i: 100 + i),
                   synth_prices("SPMO", f=lambda i: 100 + 2 * i)])
    m = monthly_table(p, dt.date(2021, 12, 15))
    tech = pd.DataFrame({"month": ["2021-05", "2021-06"], "rel_pb_log": [0.1, 0.2], "rel_pb": np.exp([0.1, 0.2]),
                         "z_10y": [1.0, 2.5], "chg_12m_log": [np.nan, 0.3], "chg_12m": [np.nan, np.exp(0.3) - 1],
                         "source": ["french", "nowcast_xlk_spy"], "is_proxy": True})
    s = build_signals(m, tech).set_index("month")
    assert list(s.reset_index().columns) == SIGNALS_MONTHLY
    r = s.loc["2021-06"]
    assert r.t1_sp500_dd == 0 and r.sp500_above_sma10 == True
    assert np.isclose(r.t2_spmo_minus_spx_month, r.spmo_return - r.sp500_return) and r.t2_spmo_minus_spx_month > 0
    assert s.loc["2021-05", "t4_relpb_z"] == 1.0
    assert pd.isna(r.t4_relpb_z) and r.t4_relpb_z_nowcast == 2.5          # nowcast kept out of main columns
    assert not s.loc["2021-12", "month_complete"]
    j = latest_json(build_signals(m, tech))
    assert j["latest_complete_month"]["month"] == "2021-11"


@pytest.mark.skipif(not SIG.exists(), reason="run the pipeline first")
def test_published_signals_file():
    s = pd.read_csv(SIG)
    assert list(s.columns) == SIGNALS_MONTHLY
    assert s.month.is_unique and s.month.is_monotonic_increasing
    c = s[s.month_complete]
    assert (c.t1_sp500_dd.dropna() >= 0).all()
    j = json.loads(LATEST.read_text())
    assert j["latest_complete_month"]["month"] == c.month.iloc[-1]


@pytest.mark.skipif(not SIG.exists(), reason="run the pipeline first")
def test_signals_match_research_signals():
    """Phase 1 signals must reproduce backtest/data.py::signals() on the overlapping months (rounding only)."""
    sys.path.insert(0, "/workspace/wharton/backtest"); sys.dont_write_bytecode = True
    try:
        import data as D
    except Exception as e:  # research inputs missing -> cannot compare
        pytest.skip(f"research backtest unavailable: {e}")
    r = D.signals(D.build_long()); r.index = r.index.astype(str)
    g = pd.read_csv(SIG, index_col=0); g = g[g.month_complete]
    for a, b in [("DD", "t1_sp500_dd"), ("SMA10", "t1_sma10"), ("SPX", "t1_sp500_close"),
                 ("RELPB_Z", "t4_relpb_z"), ("RELPB_D12", "t4_relpb_d12"), ("X", "t2_spmo_minus_spx_month")]:
        j = pd.concat([r[a], g[b]], axis=1).dropna()
        if a == "X":
            j = j.loc["2015-12":]   # research X uses SPMO only from 2015-11 (French proxy before)
        assert len(j) > 100, a
        assert (j[a] - j[b]).abs().max() < 1e-5, a
