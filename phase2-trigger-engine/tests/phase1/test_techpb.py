"""Reproduce the research T4 readings from the cached real French data (offline)."""
import numpy as np
import pandas as pd
import pytest
from checker import techpb


@pytest.fixture(scope="module")
def tech():
    ind, _, _ = techpb.fetch_french("industry12", live=False)
    fac, _, _ = techpb.fetch_french("factors", live=False)
    return techpb.build_tech_pb(techpb.french_rel_pb(ind, fac)).set_index("month")


def test_research_readings(tech):
    # optimized-triggers.md / trigger-market-research.md: z=1.13 and -1.5% (Sep 2026); 3.07 (Feb 2000); 2.37 (Jan 1999)
    assert round(tech.loc["2026-09", "z_10y"], 2) == 1.13
    assert round(tech.loc["2026-09", "chg_12m"], 3) == -0.015
    assert round(tech.loc["2000-02", "z_10y"], 2) == 3.07
    assert round(tech.loc["1999-01", "z_10y"], 2) == 2.37
    assert tech.is_proxy.all() and (tech.source == "french").all()


def test_nowcast_is_labelled():
    fr = pd.Series([0.1, 0.2], index=pd.PeriodIndex(["2026-08", "2026-09"], freq="M"))
    m = pd.DataFrame({"month": ["2026-10", "2026-10"], "ticker": ["XLK", "SPY"], "ret_m": [0.10, 0.0],
                      "month_complete": [True, True]})
    t = techpb.build_tech_pb(fr, m).set_index("month")
    assert t.loc["2026-10", "source"] == "nowcast_xlk_spy"
    assert np.isclose(t.loc["2026-10", "rel_pb_log"], 0.2 + np.log(1.1))
