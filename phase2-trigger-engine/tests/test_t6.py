"""T6 reports Phase 3's glide position: the fraction from optimize.glide_fraction
(default glide_mode research_monthly, a = clip((m-33)/27, 0, 1) at the latest quarter-end
month) and the trade-quarter label from optimize.glide_step. Nothing is hand-computed."""
import datetime as dt

import pytest

from trigger_engine.rules import evaluate_t6, glide_progress

D = dt.date
targets = pytest.importorskip("optimize.targets")


def _phase3(asof, run_date=None):
    return targets.glide_fraction(asof_date=asof, run_date=run_date)


def test_not_started_before_first_trade_quarter(cfg):
    o = evaluate_t6(cfg, D(2030, 8, 31))                       # trades 2030-09-03 (Q3 2030)
    assert o.result.status == "not_scheduled" and not o.result.active
    assert o.result.values["quarter_label"] == "quarter 0 of 10" and o.result.values["trade_date"] == "2030-09-03"


def test_first_quarter_label_fraction_from_phase3(cfg):
    o = evaluate_t6(cfg, D(2030, 9, 30))                       # trades 2030-10-01
    v = o.result.values
    assert o.result.status == "fired" and v["quarter"] == 1 and v["of"] == 10
    assert v["fraction"] == _phase3(D(2030, 9, 30))["fraction"]
    assert v["glide_mode"] == targets.glide_mode() and f"{v['fraction']:.6f}" in o.result.reason
    assert evaluate_t6(cfg, D(2030, 10, 31)).result.status == "active"


def test_quarter_end_labels_and_fractions(cfg):
    o = evaluate_t6(cfg, D(2030, 12, 31))
    assert o.result.values["quarter"] == 2 and o.result.values["trade_date"] == "2031-01-02"
    assert o.result.values["fraction"] == _phase3(D(2030, 12, 31))["fraction"]
    last = evaluate_t6(cfg, D(2032, 12, 31))
    v = last.result.values
    assert v["quarter_label"] == "quarter 10 of 10" and v["evaluated_month"] == "2032-12"
    assert v["fraction"] == targets.research_fraction(v["m"]) == _phase3(D(2032, 12, 31))["fraction"]
    if targets.glide_mode() == "research_monthly":
        assert v["fraction"] < 1.0                             # Jan 2033 trade: 26/27 under research_monthly
    assert "glide fraction applied by Phase 3" in last.result.reason


def test_run_date_input_passed_to_phase3(cfg):
    o = evaluate_t6(cfg, D(2030, 12, 30), run_date=D(2030, 12, 31))   # a trade still in Q4
    assert o.result.values["quarter"] == 1
    assert o.result.values["fraction"] == _phase3(D(2030, 12, 30), D(2030, 12, 31))["fraction"]


def test_engine_passes_run_date(cfg):
    from trigger_engine import CheckerInputs, evaluate
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31)), None, cfg)
    assert r.signals["T6"].values["quarter"] == 2
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31), run_date=D(2030, 12, 31)), None, cfg)
    assert r.signals["T6"].values["quarter"] == 1


def test_legacy_label_keys_for_phase4(cfg):
    v = evaluate_t6(cfg, D(2031, 6, 30)).result.values
    assert (v["step"], v["steps"], v["step_label"]) == (v["quarter"], v["of"], f"{v['quarter']} of {v['of']}")


def test_fallback_without_optimize(cfg, monkeypatch):
    import builtins
    real = builtins.__import__

    def fake(name, *a, **k):
        if name.startswith("optimize"):
            raise ImportError(name)
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake)
    g = glide_progress(D(2030, 12, 31), cfg)
    assert g["fraction"] is None and g["quarter"] == 2 and g["of"] == 10
    assert "not available" in evaluate_t6(cfg, D(2030, 12, 31)).result.reason


def test_no_weights_emitted(cfg):
    o = evaluate_t6(cfg, D(2031, 6, 30))
    assert not [k for k in o.result.values if "weight" in k or "mix" in k]


def test_matches_optimize_cross_check(cfg):
    d = D(2030, 6, 30)
    while d <= D(2034, 3, 31):
        g = glide_progress(d, cfg)
        p3 = _phase3(d)
        assert (g["quarter"], g["of"], g["fraction"]) == (p3["quarter"], p3["of"], p3["fraction"]), d
        assert g["quarter"] == targets.glide_step_for_asof(d)
        d = (d + dt.timedelta(days=32)).replace(day=1)
        d = (d + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
