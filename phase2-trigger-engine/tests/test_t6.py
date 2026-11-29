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
    assert glide_progress(dt.date(2034, 6, 30), cfg)[1:] == (10, 10)   # clamped


def test_other_conventions(cfg):
    bt = replace(cfg, t6=replace(cfg.t6, step_convention="backtest", total_steps=9))
    assert glide_progress(dt.date(2030, 10, 31), bt) == (True, 0, 9)
    assert glide_progress(dt.date(2033, 1, 31), bt)[1:] == (9, 9)
    n9 = replace(cfg, t6=replace(cfg.t6, step_convention="nine_step_ends_q4_2032", total_steps=9))
    assert glide_progress(dt.date(2032, 12, 31), n9)[1:] == (9, 9)


def test_no_weights_emitted(cfg):
    o = evaluate_t6(cfg, dt.date(2031, 6, 30))
    assert "group_weights" not in o.result.values and "target_weights" not in o.result.values


def test_step_labels_first_last_before(cfg):
    before = evaluate_t6(cfg, dt.date(2030, 9, 30)).result
    assert before.status == "not_scheduled" and before.values["step_label"] == "0 of 10"
    first = evaluate_t6(cfg, dt.date(2030, 10, 31)).result
    assert first.values["step_label"] == "1 of 10" and "step 1 of 10" in first.reason
    last = evaluate_t6(cfg, dt.date(2033, 1, 31)).result
    assert last.values["step_label"] == "10 of 10" and "step 10 of 10" in last.reason
    assert last.values["fraction"] == 1.0
    assert evaluate_t6(cfg, dt.date(2032, 12, 31)).result.values["step_label"] == "9 of 10"


def test_matches_optimize_glide_step(cfg):
    targets = __import__("pytest").importorskip("optimize.targets")
    for d in [dt.date(2030, 9, 30), dt.date(2030, 10, 31), dt.date(2031, 1, 2), dt.date(2032, 6, 30),
              dt.date(2033, 1, 31), dt.date(2034, 3, 31)]:
        started, step, steps = glide_progress(d, cfg)
        assert step == targets.glide_step(d) and steps == targets.glide_total_steps()
