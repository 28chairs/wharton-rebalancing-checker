import datetime as dt
from dataclasses import replace

from trigger_engine.inputs import TechValuationInputs as T
from trigger_engine.rules import evaluate_t4
from trigger_engine.state import T4State

D = dt.date(2029, 6, 30)
OFF = T4State()
ON = T4State(True, "2029-01-31")


def test_fires(cfg):
    o = evaluate_t4(T(2.3, 1.30, 1.0), OFF, cfg, D)
    assert o.result.status == "fired" and o.state == T4State(True, "2029-06-30") and o.result.active


def test_not_fired_sept_2026_reading(cfg):
    # optimized-triggers.md: z = 1.13, 12-month change -1.5%
    o = evaluate_t4(T(1.13, 0.985, 1.0), OFF, cfg, D)
    assert o.result.status == "not_fired" and o.state == OFF


def test_needs_both_conditions(cfg):
    assert evaluate_t4(T(2.5, 1.10, 1.0), OFF, cfg, D).result.status == "not_fired"
    assert evaluate_t4(T(1.9, 1.50, 1.0), OFF, cfg, D).result.status == "not_fired"


def test_exact_entry_thresholds_are_strict(cfg):
    # "above 2" and "more than 25%" -> exact values do not fire
    assert evaluate_t4(T(2.0, 1.30, 1.0), OFF, cfg, D).result.status == "not_fired"
    assert evaluate_t4(T(2.3, 1.25, 1.0), OFF, cfg, D).result.status == "not_fired"
    assert evaluate_t4(T(2.0001, 1.2501, 1.0), OFF, cfg, D).result.status == "fired"


def test_restore_strictly_below_half(cfg):
    o = evaluate_t4(T(0.5, None, None), ON, cfg, D)
    assert o.result.status == "active" and o.state == ON
    o = evaluate_t4(T(0.49, None, None), ON, cfg, D)
    assert o.result.status == "released" and o.state == OFF and o.result.state_changed


def test_trim_persists_between(cfg):
    o = evaluate_t4(T(1.2, 0.9, 1.0), ON, cfg, D)       # z fell under 2 but not under 0.5
    assert o.result.status == "active" and o.result.active


def test_log_d12_input_threshold_from_config(cfg):
    import math
    th = math.log(1 + cfg.t4.rel_multiple_rise_12m)
    assert round(th, 4) == 0.2231
    # exact ln(1.25) does not fire ("more than"); just above does; backtest's 0.22 does not
    assert evaluate_t4(T(2.3, t4_relpb_d12=th), OFF, cfg, D).result.status == "not_fired"
    assert evaluate_t4(T(2.3, t4_relpb_d12=th + 1e-6), OFF, cfg, D).result.status == "fired"
    assert evaluate_t4(T(2.3, t4_relpb_d12=0.22), OFF, cfg, D).result.status == "not_fired"
    o = evaluate_t4(T(2.3, t4_relpb_d12=0.30), OFF, cfg, D)
    assert o.result.values["d12_threshold_log"] == round(th, 6)


def test_d12_input_preferred_over_levels(cfg):
    assert evaluate_t4(T(2.3, 1.5, 1.0, t4_relpb_d12=0.10), OFF, cfg, D).result.status == "not_fired"


def test_threshold_change_flows_to_log_compare(cfg):
    c = replace(cfg, t4=replace(cfg.t4, rel_multiple_rise_12m=0.10))
    assert evaluate_t4(T(2.3, t4_relpb_d12=0.12), OFF, c, D).result.status == "fired"


def test_missing_skipped(cfg):
    assert evaluate_t4(None, ON, cfg, D).result.status == "skipped"
    assert evaluate_t4(None, ON, cfg, D).state == ON
    assert evaluate_t4(T(2.5, None, 1.0), OFF, cfg, D).result.status == "skipped"
