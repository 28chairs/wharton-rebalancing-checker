import datetime as dt
from dataclasses import replace

from trigger_engine.rules import evaluate_t6, glide_progress


def test_not_started_before_q4_2030(cfg):
    o = evaluate_t6(cfg, dt.date(2030, 9, 30))
    assert o.result.status == "not_scheduled" and not o.result.active and o.result.values["step"] == 0


def test_exact_start_quarter_is_step_1_of_10(cfg):
    # boundary: first month of Q4 2030 is the first glide quarter (ten_step convention)
    assert glide_progress(dt.date(2030, 10, 31), cfg) == (True, 1, 10)
    o = evaluate_t6(cfg, dt.date(2030, 10, 31))
    assert o.result.status == "active" and o.result.active and not o.result.state_changed


def test_quarter_end_run_reports_fired(cfg):
    o = evaluate_t6(cfg, dt.date(2030, 12, 31))
    assert o.result.status == "fired" and o.result.state_changed and o.result.values["step"] == 1


def test_matches_phase3_ten_step(cfg):
    # optimize/targets.py glide_step: 2031Q1 -> 2 of 10, 2032Q4 -> 9, 2033Q1 -> 10 (end mix)
    assert glide_progress(dt.date(2031, 1, 31), cfg)[1:] == (2, 10)
    assert glide_progress(dt.date(2032, 12, 31), cfg)[1:] == (9, 10)
    o = evaluate_t6(cfg, dt.date(2033, 1, 31))
    assert o.result.values["step"] == 10 and o.result.values["fraction"] == 1.0
    assert o.result.values["end_mix"] == {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35}
    assert glide_progress(dt.date(2034, 6, 30), cfg)[1:] == (10, 10)   # clamped


def test_other_conventions(cfg):
    bt = replace(cfg, t6=replace(cfg.t6, step_convention="backtest"))
    assert glide_progress(dt.date(2030, 10, 31), bt) == (True, 0, 9)
    assert glide_progress(dt.date(2033, 1, 31), bt)[1:] == (9, 9)
    n9 = replace(cfg, t6=replace(cfg.t6, step_convention="nine_step_ends_q4_2032"))
    assert glide_progress(dt.date(2032, 12, 31), n9)[1:] == (9, 9)


def test_no_weights_emitted(cfg):
    o = evaluate_t6(cfg, dt.date(2031, 6, 30))
    assert "group_weights" not in o.result.values and "target_weights" not in o.result.values
