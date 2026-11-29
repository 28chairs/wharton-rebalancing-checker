import datetime as dt

import pytest

from trigger_engine.inputs import HoldingsInputs
from trigger_engine.rules import evaluate_t5, t5_growth_path


def H(a, b=None):
    return HoldingsInputs(b or {"SGOV": 10000.0, "QUAL": 90000.0}, a)


def test_growth_path_matches_research_table(cfg):
    # rebalancing-checker-brainstorm.md L_t table
    expected = {2028: 321000, 2029: 343470, 2030: 367513, 2031: 393239, 2032: 420766, 2033: 450219}
    for y, v in expected.items():
        assert t5_growth_path(y, cfg) == pytest.approx(v, abs=1)


def test_not_scheduled_outside_january(cfg):
    assert evaluate_t5(H(1.0), cfg, dt.date(2030, 2, 28)).result.status == "not_scheduled"
    assert evaluate_t5(H(1.0), cfg, dt.date(2028, 1, 31)).result.status == "not_scheduled"
    assert evaluate_t5(H(1.0), cfg, dt.date(2034, 1, 31)).result.status == "not_scheduled"


def test_watch_fires(cfg):
    o = evaluate_t5(H(320000.0), cfg, dt.date(2030, 1, 31))
    assert o.result.status == "watch" and not o.result.active
    assert o.result.values["projected_gap"] > 0 and "No early earmark" in o.result.reason


def test_watch_not_flagged(cfg):
    o = evaluate_t5(H(398000.0), cfg, dt.date(2031, 1, 31))
    assert o.result.status == "not_fired"


def test_watch_exact_funded_ratio(cfg):
    # below 95% is strict: exactly 95% is not flagged even if the projection falls short
    L = t5_growth_path(2029, cfg)
    o = evaluate_t5(H(0.95 * L), cfg, dt.date(2029, 1, 31))
    assert o.result.values["projection_2033"] < cfg.t5.reserve
    assert o.result.status == "not_fired"
    assert evaluate_t5(H(0.95 * L - 1), cfg, dt.date(2029, 1, 31)).result.status == "watch"


def test_watch_exact_projection(cfg):
    # projection exactly equal to the reserve does not "fall short"
    # (no real A can be < 95% of path AND project exactly to R, so isolate the projection test)
    from dataclasses import replace
    c = replace(cfg, t5=replace(cfg.t5, watch_funded_ratio=2.0))
    A = cfg.t5.reserve / 1.05 ** 2
    assert evaluate_t5(H(A), c, dt.date(2031, 1, 31)).result.status == "not_fired"
    assert evaluate_t5(H(A - 1), c, dt.date(2031, 1, 31)).result.status == "watch"


def test_2033_transfer_shortfall(cfg):
    o = evaluate_t5(H(400000.0, {"SGOV": 70000.0, "QUAL": 130000.0}), cfg, dt.date(2033, 1, 31))
    assert o.result.status == "fired" and o.result.values["transfer"] == pytest.approx(58112.0)


def test_2033_transfer_capped_by_b(cfg):
    o = evaluate_t5(H(300000.0, {"SGOV": 50000.0, "QUAL": 50000.0}), cfg, dt.date(2033, 1, 31))
    assert o.result.values["transfer"] == pytest.approx(100000.0)


def test_2033_no_shortfall(cfg):
    o = evaluate_t5(H(458112.0), cfg, dt.date(2033, 1, 31))
    assert o.result.status == "not_fired" and o.result.values["transfer"] == 0.0


def test_missing_section_a_skipped(cfg):
    assert evaluate_t5(None, cfg, dt.date(2030, 1, 31)).result.status == "skipped"
    assert evaluate_t5(H(None), cfg, dt.date(2030, 1, 31)).result.status == "skipped"
