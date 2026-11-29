import numpy as np
import pandas as pd
from checker.fundamentals import t3_inputs
from checker.schema import FUNDAMENTALS


def row(t, f, pe, eps, ni, ebitda, debt, eq):
    return dict(ticker=t, freq=f, period_end=pe, diluted_eps=eps, net_income=ni, ebitda=ebitda,
                total_debt=debt, stockholders_equity=eq, currency="USD", fetched_at="x")


def test_t3_math_quarterly_and_annual():
    f = pd.DataFrame([
        row("AAA", "Q", "2026-09-30", 0.8, 80, 100, 200, 1000),
        row("AAA", "Q", "2026-06-30", 1.0, 100, 100, 200, 1000),
        row("AAA", "Q", "2025-09-30", 1.0, 100, 120, 200, 1000),
        row("AAA", "A", "2025-12-31", 4.0, 400, 500, 600, 2000),
        row("AAA", "A", "2024-12-31", 5.0, 500, 500, 500, 2000),
        row("BBB", "A", "2025-12-31", 1.0, 10, -5, 50, 100),
        row("BBB", "A", "2024-12-31", -1.0, -10, 5, 50, 100),
    ], columns=FUNDAMENTALS)
    t = t3_inputs(f).set_index(["ticker", "basis"])
    q = t.loc[("AAA", "quarterly_yoy_early_warning")]
    assert not q.official and q.prior_period_end == "2025-09-30"
    assert np.isclose(q.eps_change, -0.2)
    assert np.isclose(q.roe, 0.32) and np.isclose(q.roe_change_pts, -8.0)   # annualized x4
    assert np.isclose(q.debt_ebitda, 0.5) and np.isclose(q.debt_ebitda_change, 0.5 - 200 / 480)
    a = t.loc[("AAA", "annual")]
    assert a.official
    assert np.isclose(a.eps_change, -0.2) and np.isclose(a.roe_change_pts, -5.0) and np.isclose(a.debt_ebitda_change, 0.2)
    assert (a.eps_status, a.roe_status, a.debt_ebitda_status, a.n_evaluable) == ("evaluable",) * 3 + (3,)
    b = t.loc[("BBB", "annual")]
    assert pd.isna(b.eps_change) and b.eps_status == "not_evaluable" and b.eps_reason == "prior_eps_not_positive"
    assert pd.isna(b.debt_ebitda_change) and b.debt_ebitda_reason == "ebitda_not_positive"
    assert b.roe_status == "evaluable" and b.n_evaluable == 1


def test_missing_debt_line_not_evaluable():
    f = pd.DataFrame([row("ANX", "A", "2025-12-31", 2.0, 20, 50, np.nan, 100),
                      row("ANX", "A", "2024-12-31", 1.0, 10, 40, np.nan, 90)], columns=FUNDAMENTALS)
    r = t3_inputs(f).iloc[0]
    assert r.debt_ebitda_status == "not_evaluable" and r.debt_ebitda_reason == "total_debt_missing"
    assert pd.isna(r.debt_ebitda_change) and r.n_evaluable == 2


def test_no_prior_year():
    f = pd.DataFrame([row("NEW", "A", "2025-12-31", 2.0, 20, 50, 10, 100)], columns=FUNDAMENTALS)
    r = t3_inputs(f).iloc[0]
    assert {r.eps_reason, r.roe_reason, r.debt_ebitda_reason} == {"no_prior_period"} and r.n_evaluable == 0
