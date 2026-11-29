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


def test_log_measure_option(cfg):
    c = replace(cfg, t4=replace(cfg.t4, rise_measure="log"))
    assert evaluate_t4(T(2.3, 1.25, 1.0), OFF, c, D).result.status == "not_fired"
    assert evaluate_t4(T(2.3, 1.26, 1.0), OFF, c, D).result.status == "fired"


def test_missing_skipped(cfg):
    assert evaluate_t4(None, ON, cfg, D).result.status == "skipped"
    assert evaluate_t4(None, ON, cfg, D).state == ON
    assert evaluate_t4(T(2.5, None, 1.0), OFF, cfg, D).result.status == "skipped"
