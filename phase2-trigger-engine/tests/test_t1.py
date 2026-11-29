import datetime as dt
from dataclasses import replace

from trigger_engine.config import config_from_dict
from trigger_engine.inputs import MarketInputs
from trigger_engine.rules import evaluate_t1
from trigger_engine.state import T1State

D = dt.date(2029, 3, 31)
NORMAL = T1State()


def mk(close, high=100.0, ma=None, data_date=None):
    return MarketInputs(close, high, ma if ma is not None else close + 5, data_date)


def cfg_with(cfg, **t1):
    return replace(cfg, t1=replace(cfg.t1, **t1))


def test_fires_defensive(cfg):
    o = evaluate_t1(mk(88.0), NORMAL, cfg, D)
    assert o.result.status == "fired" and o.result.active and o.result.state_changed
    assert o.state.stage == "defensive" and o.result.values["stage_after"] == "defensive"
    assert o.state.since == o.state.entered == "2029-03-31"
    assert "12.0% below" in o.result.reason


def test_not_fired_just_under(cfg):
    o = evaluate_t1(mk(90.01), NORMAL, cfg, D)
    assert o.result.status == "not_fired" and o.state == NORMAL and not o.result.active


def test_exact_10pct_is_inclusive(cfg):
    # "10% or more below its 52-week high" -> exactly 10.0% fires
    o = evaluate_t1(mk(90.0), NORMAL, cfg, D)
    assert o.result.status == "fired" and o.state.stage == "defensive"
    o = evaluate_t1(MarketInputs(4500.0, 5000.0, 4800.0), NORMAL, cfg, D)
    assert o.state.stage == "defensive"


def test_exact_15pct_escalates(cfg):
    o = evaluate_t1(mk(85.0), NORMAL, cfg, D)
    assert o.state.stage == "escalated" and o.result.values["stage_after"] == "escalated"
    o = evaluate_t1(mk(85.01), NORMAL, cfg, D)
    assert o.state.stage == "defensive"


def test_defensive_to_escalated(cfg):
    s = T1State("defensive", "2029-02-28", "2029-02-28")
    o = evaluate_t1(mk(84.0), s, cfg, D)
    assert o.result.status == "fired" and o.state.stage == "escalated"
    assert o.state.entered == "2029-02-28" and o.state.since == "2029-03-31"
    assert "escalation" in o.result.reason


def test_defensive_holds_until_ma(cfg):
    s = T1State("defensive", "2029-02-28", "2029-02-28")
    o = evaluate_t1(mk(93.0, ma=95.0), s, cfg, D)       # drawdown recovered but still below MA
    assert o.result.status == "active" and o.state == s and o.result.active


def test_redeploy_strictly_above_ma(cfg):
    s = T1State("escalated", "2029-02-28", "2029-01-31")
    eq = evaluate_t1(mk(95.0, ma=95.0), s, cfg, D)      # equal is not "above"
    assert eq.result.status == "active" and eq.state == s
    up = evaluate_t1(mk(95.01, ma=95.0), s, cfg, D)
    assert up.result.status == "released" and up.state == NORMAL and up.result.state_changed
    assert not up.result.active and "redeploy" in up.result.reason


def test_redeploy_even_if_still_in_drawdown(cfg):
    s = T1State("defensive", "2029-02-28", "2029-02-28")
    o = evaluate_t1(mk(88.0, ma=87.0), s, cfg, D)
    assert o.result.status == "released" and o.state == NORMAL


def test_no_deescalation_by_default(cfg):
    s = T1State("escalated", "2029-02-28", "2029-01-31")
    o = evaluate_t1(mk(88.0, ma=95.0), s, cfg, D)
    assert o.state.stage == "escalated" and o.result.status == "active"


def test_deescalation_option(cfg):
    c = cfg_with(cfg, allow_deescalation=True)
    s = T1State("escalated", "2029-02-28", "2029-01-31")
    o = evaluate_t1(mk(88.0, ma=95.0), s, c, D)
    assert o.state.stage == "defensive" and o.result.status == "fired"


def test_same_month_redeploy_default(cfg):
    # drawdown >= 10% but close above the 10-month MA in the same month: backtest-compatible default
    o = evaluate_t1(mk(89.0, ma=88.0), NORMAL, cfg, D)
    assert o.result.status == "not_fired" and o.state == NORMAL
    c = cfg_with(cfg, allow_same_month_redeploy=False)
    o2 = evaluate_t1(mk(89.0, ma=88.0), NORMAL, c, D)
    assert o2.result.status == "fired" and o2.state.stage == "defensive"


def test_full_cycle(cfg):
    path = [
        (dt.date(2029, 1, 31), 97.0, 96.0, "normal", "not_fired"),
        (dt.date(2029, 2, 28), 89.0, 95.0, "defensive", "fired"),
        (dt.date(2029, 3, 31), 80.0, 93.0, "escalated", "fired"),
        (dt.date(2029, 4, 30), 87.0, 91.0, "escalated", "active"),
        (dt.date(2029, 5, 31), 92.0, 90.0, "normal", "released"),
        (dt.date(2029, 6, 30), 94.0, 90.5, "normal", "not_fired"),
    ]
    s = NORMAL
    for d, close, ma, stage, status in path:
        o = evaluate_t1(mk(close, ma=ma), s, cfg, d)
        assert (o.state.stage, o.result.status) == (stage, status), d
        s = o.state


def test_missing_data_skips_and_keeps_state(cfg):
    s = T1State("defensive", "2029-02-28", "2029-02-28")
    o = evaluate_t1(MarketInputs(90.0, None, 95.0), s, cfg, D)
    assert o.result.status == "skipped" and o.state == s and o.result.active
    o = evaluate_t1(None, NORMAL, cfg, D)
    assert o.result.status == "skipped"


def test_future_data_date_is_stale(cfg):
    o = evaluate_t1(mk(80.0, data_date=dt.date(2029, 4, 30)), NORMAL, cfg, D)
    assert o.result.status == "skipped" and o.state == NORMAL


def test_not_month_end(cfg):
    o = evaluate_t1(mk(80.0), NORMAL, cfg, dt.date(2029, 3, 15))
    assert o.result.status == "not_scheduled" and o.state == NORMAL


def test_pure_and_deterministic(cfg):
    a = evaluate_t1(mk(88.0), NORMAL, cfg, D)
    b = evaluate_t1(mk(88.0), NORMAL, cfg, D)
    assert a == b
