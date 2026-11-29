import pytest
import datetime as dt
from dataclasses import replace

from trigger_engine.inputs import MomentumInputs
from trigger_engine.rules import evaluate_t2
from trigger_engine.state import T2State

D = dt.date(2029, 1, 31)
OFF = T2State()


def mom(diffs, base=0.01, months=None):
    sp = [base] * len(diffs)
    return MomentumInputs([base + d for d in diffs], sp, months)


def test_fires(cfg):
    o = evaluate_t2(mom([-0.006, -0.007, -0.005]), OFF, cfg, D)
    assert o.result.status == "fired" and o.result.active
    assert o.state == T2State(True, "2029-01", "2029-07")
    assert "3 consecutive months" in o.result.reason and "ends 2029-07" in o.result.reason


def test_not_fired_when_one_month_beats(cfg):
    o = evaluate_t2(mom([-0.02, 0.001, -0.02]), OFF, cfg, D)
    assert o.result.status == "not_fired" and o.state == OFF
    assert o.result.values["months_trailing"] == 2


def test_not_fired_small_total(cfg):
    o = evaluate_t2(mom([-0.004, -0.005, -0.005]), OFF, cfg, D)     # total -1.4%
    assert o.result.status == "not_fired"


def test_exact_1_5pct_is_strict_like_engine_py(cfg):
    # backtest/engine.py line 40: fires only when cum < -delta, so exactly -1.5% does NOT fire
    assert cfg.t2.shortfall_inclusive is False
    o = evaluate_t2(MomentumInputs([0.0, 0.0, 0.0], [0.005, 0.005, 0.005]), OFF, cfg, D)
    assert o.result.status == "not_fired"
    assert evaluate_t2(mom([-0.005, -0.005, -0.005]), OFF, cfg, D).result.status == "not_fired"
    assert evaluate_t2(mom([-0.005, -0.005, -0.00501]), OFF, cfg, D).result.status == "fired"


def test_trails_is_strict(cfg):
    # engine.py line 36: a month counts only if x < 0; a tie breaks the streak
    assert evaluate_t2(mom([-0.03, 0.0, -0.03]), OFF, cfg, D).result.status == "not_fired"


def test_shortfall_is_plain_sum(cfg):
    # engine.py line 39: cum = np.nansum(X[i-k+1:i+1]) (sum of monthly differences, not compounded)
    o = evaluate_t2(mom([-0.004, -0.006, -0.0055]), OFF, cfg, D)
    assert o.result.values["total_difference"] == pytest.approx(-0.0155)
    assert o.result.status == "fired"


def test_uses_last_three_months(cfg):
    o = evaluate_t2(mom([0.05, -0.006, -0.006, -0.006]), OFF, cfg, D)
    assert o.result.status == "fired"


def test_six_month_hold_cycle(cfg):
    s = evaluate_t2(mom([-0.01, -0.01, -0.01]), OFF, cfg, dt.date(2029, 1, 31)).state
    statuses = []
    for m, d in [(2, 28), (3, 31), (4, 30), (5, 31), (6, 30)]:
        # even a strong reversal does not end the hold early, and no re-fire during the hold
        o = evaluate_t2(mom([0.05, 0.05, 0.05]), s, cfg, dt.date(2029, m, d))
        statuses.append(o.result.status)
        assert o.state == s and o.result.active
    assert statuses == ["active"] * 5
    o = evaluate_t2(mom([-0.01, -0.01, -0.01]), s, cfg, dt.date(2029, 7, 31))
    assert o.result.status == "released" and o.state == OFF and not o.result.active
    # retest next month: can fire again
    o = evaluate_t2(mom([-0.01, -0.01, -0.01]), o.state, cfg, dt.date(2029, 8, 31))
    assert o.result.status == "fired" and o.state.end_month == "2030-02"


def test_hold_runs_without_return_data(cfg):
    s = T2State(True, "2029-01", "2029-07")
    assert evaluate_t2(None, s, cfg, dt.date(2029, 3, 31)).result.status == "active"


def test_missing_returns_skipped(cfg):
    o = evaluate_t2(MomentumInputs([-0.01, -0.01], [0.0, 0.0]), OFF, cfg, D)
    assert o.result.status == "skipped" and o.state == OFF
    o = evaluate_t2(MomentumInputs([-0.01, None, -0.01], [0.0, 0.0, 0.0]), OFF, cfg, D)
    assert o.result.status == "skipped"


def test_month_label_mismatch_skipped(cfg):
    o = evaluate_t2(mom([-0.01] * 3, months=["2028-09", "2028-10", "2028-11"]), OFF, cfg, D)
    assert o.result.status == "skipped"
    o = evaluate_t2(mom([-0.01] * 3, months=["2028-11", "2028-12", "2029-01"]), OFF, cfg, D)
    assert o.result.status == "fired"


def test_compound_option(cfg):
    c = replace(cfg, t2=replace(cfg.t2, shortfall_aggregation="compound"))
    o = evaluate_t2(mom([-0.006, -0.006, -0.006], base=0.05), OFF, c, D)
    assert o.result.status == "fired"
