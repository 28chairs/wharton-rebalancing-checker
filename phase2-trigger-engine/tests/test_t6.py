import datetime as dt
from dataclasses import replace

import pytest

from trigger_engine.rules import evaluate_t6, glide_progress

D = dt.date


def test_not_started_before_first_trade_quarter(cfg):
    # asof 2030-08-31 trades 2030-09-03 (Q3 2030): before the glide
    o = evaluate_t6(cfg, D(2030, 8, 31))
    assert o.result.status == "not_scheduled" and not o.result.active
    assert o.result.values["step_label"] == "0 of 10" and o.result.values["trade_date"] == "2030-09-03"


def test_first_step_is_trades_in_q4_2030(cfg):
    # asof 2030-09-30 (quarter-end data) trades 2030-10-01 -> step 1 of 10
    o = evaluate_t6(cfg, D(2030, 9, 30))
    assert o.result.values["step_label"] == "1 of 10" and o.result.status == "fired"
    assert "step 1 of 10" in o.result.reason
    assert glide_progress(D(2030, 10, 31), cfg) == (True, 1, 10)
    assert evaluate_t6(cfg, D(2030, 10, 31)).result.status == "active"


def test_quarter_end_data_gives_next_quarter_step(cfg):
    # Roy's Phase 3 follow-up: 2030-12-31 -> 2 (trade 2031-01-02), 2032-12-31 -> 10 (trade January 2033)
    o = evaluate_t6(cfg, D(2030, 12, 31))
    assert o.result.values["step_label"] == "2 of 10" and o.result.values["trade_date"] == "2031-01-02"
    last = evaluate_t6(cfg, D(2032, 12, 31))
    assert last.result.values["step_label"] == "10 of 10" and last.result.values["fraction"] == 1.0
    assert "step 10 of 10" in last.result.reason
    assert glide_progress(D(2034, 6, 30), cfg)[1:] == (10, 10)          # clamped


def test_run_date_input_drives_step(cfg):
    assert glide_progress(D(2030, 12, 31), cfg, run_date=D(2031, 1, 2))[1] == 2
    o = evaluate_t6(cfg, D(2030, 12, 30), run_date=D(2030, 12, 31))    # a trade still in Q4
    assert o.result.values["step"] == 1


def test_other_conventions(cfg):
    bt = replace(cfg, t6=replace(cfg.t6, step_convention="backtest", total_steps=9))
    assert glide_progress(D(2030, 9, 30), bt) == (True, 0, 9)
    assert glide_progress(D(2032, 12, 31), bt)[1:] == (9, 9)
    n9 = replace(cfg, t6=replace(cfg.t6, step_convention="nine_step_ends_q4_2032", total_steps=9))
    assert glide_progress(D(2032, 9, 30), n9)[1:] == (9, 9)


def test_engine_passes_run_date(cfg):
    from trigger_engine import CheckerInputs, evaluate
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31)), None, cfg)
    assert r.signals["T6"].values["step_label"] == "2 of 10"
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31), run_date=D(2030, 12, 31)), None, cfg)
    assert r.signals["T6"].values["step_label"] == "1 of 10"


def test_no_weights_emitted(cfg):
    o = evaluate_t6(cfg, D(2031, 6, 30))
    assert not [k for k in o.result.values if "weight" in k or "mix" in k]


def test_matches_optimize_glide_step_for_asof(cfg):
    targets = pytest.importorskip("optimize.targets")
    d = D(2030, 6, 30)
    while d <= D(2034, 3, 31):
        started, step, steps = glide_progress(d, cfg)
        assert step == targets.glide_step_for_asof(d) and steps == targets.glide_total_steps(), d
        d = (d + dt.timedelta(days=32)).replace(day=1)
        d = (d + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)   # next month-end
