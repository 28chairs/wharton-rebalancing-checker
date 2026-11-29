import datetime as dt
import numpy as np
import pandas as pd
from checker import checks
from helpers import synth_prices


def codes(ws, t=None):
    return {w.code for w in ws if t is None or w.ticker == t}


def test_business_days_old():
    fri = dt.date(2026, 11, 27)
    assert checks.business_days_old(fri, dt.date(2026, 11, 29)) == 0   # Sunday
    assert checks.business_days_old(fri, dt.date(2026, 11, 30)) == 0   # Monday morning
    assert checks.business_days_old(fri, dt.date(2026, 12, 3)) == 3


def test_stale_missing_gap_nan():
    a = synth_prices("^GSPC", "2025-01-01", "2026-11-27")
    b = synth_prices("SPY", "2025-01-01", "2026-11-20")                # stale
    c = synth_prices("SPMO", "2025-01-01", "2026-11-27")
    c = c[~c.date.between("2026-06-01", "2026-06-12")]                 # gap
    d = synth_prices("QUAL", "2025-01-01", "2026-11-27")
    d.loc[d.index[-5], ["close", "adj_close"]] = np.nan                # NaN
    p = pd.concat([a, b, c, d], ignore_index=True)
    ws = checks.check_prices(p, dt.date(2026, 11, 29), tickers=["^GSPC", "SPY", "SPMO", "QUAL", "SGOV"])
    assert codes(ws, "^GSPC") == set()
    assert "STALE" in codes(ws, "SPY")
    stale = [w for w in ws if w.code == "STALE"][0]
    assert stale.severity == "error" and stale.detail["age_business_days"] == 5 and stale.triggers == ["T2"]
    assert "GAP" in codes(ws, "SPMO")
    assert "NAN" in codes(ws, "QUAL")
    assert [w.severity for w in ws if w.ticker == "SGOV"] == ["error"]
    assert "MISSING_TICKER" in codes(ws, "SGOV")
    for w in ws:
        assert set(w.to_dict()) == {"code", "severity", "dataset", "ticker", "triggers", "message", "last_date", "detail"}


def test_tech_pb_stale():
    t = pd.DataFrame({"month": ["2026-06"], "z_10y": [1.0], "chg_12m": [0.0], "source": ["french"]})
    ws = checks.check_tech_pb(t, dt.date(2026, 11, 29))
    assert ws and ws[0].code == "STALE" and ws[0].detail["lag_months"] == 4
