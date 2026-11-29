"""Phase 4 against the Phase 2/3 shapes, and (when importable) the real Phase 2/3 code."""
import datetime as dt
import json
from pathlib import Path

import pytest

from recommend.adapters import (build_run_input, holdings_from_phase1_snapshot, holdings_from_values,
                                triggers_from_engine)
from recommend.contract import RunInput
from recommend.reasons import not_fired_line
from recommend.trades import build_trade_plan

CHECKER = Path(__file__).resolve().parents[2]


def test_t1_released_redeploys_with_reason(load):
    run = load("monthly_t1_redeploy")
    plan = build_trade_plan(run)
    sgov = next(t for t in plan.trades if t.ticker == "SGOV")
    assert sgov.side == "SELL" and sgov.to_weight == pytest.approx(0.05)
    assert all(t.drivers == ["T1"] for t in plan.trades if t.kind == "rebalance")
    assert sgov.reason.startswith("T1 released (S&P -6.2% from 52-wk high, above 10-mo MA; redeploy")


def test_active_hold_off_quarter_is_no_trade(load):
    run = load("monthly_active_hold")
    assert [t.id for t in run.driving] == ["T6", "T2"]
    plan = build_trade_plan(run)
    assert plan.trades == [] and "No signal, no trade" in plan.no_trade_reason


def test_pending_review_reported_not_traded(load):
    run = load("event_t1_defend")
    line = not_fired_line(run)
    assert "Awaiting human review: T3 (SHOP 2/3 fail; awaiting review: SHOP)" in line
    assert not any("T3" in t.drivers for t in build_trade_plan(run).trades)


def test_rebalance_due_false_overrides_run_type(raw):
    d = raw("quarterly_no_signal")
    d["rebalance_due"] = False
    assert build_trade_plan(RunInput.from_dict(d)).trades == []


def test_holdings_from_values():
    h = holdings_from_values({"SPMO": 1240.0, "QUAL": 546.7, "CASH": 50.0}, {"SPMO": 124.0, "QUAL": 54.67})
    assert h["cash"] == 50.0
    assert h["positions"]["SPMO"] == {"shares": 10.0, "price": 124.0}
    with pytest.raises(ValueError, match="no price"):
        holdings_from_values({"SGOV": 100.0}, {})


def test_phase1_snapshot_holdings():
    snap = CHECKER / "snapshots" / "latest"
    if not (snap / "holdings.csv").exists():
        pytest.skip("Phase 1 snapshot not present")
    h, a_total, price_date = holdings_from_phase1_snapshot(snap)
    assert set(h["positions"]) >= {"SPMO", "QUAL", "SGOV"}
    assert all(p["price"] > 0 for p in h["positions"].values())
    assert a_total is None or a_total > 0


def test_triggers_from_engine_dict_shape():
    eng = {"as_of": "2031-03-31", "rebalance_due": True,
           "rebalance_reasons": ["quarter-end rebalance", "T2 changed state"],
           "signals": {"T2": {"trigger": "T2", "status": "fired", "active": True, "state_changed": True,
                              "reason": "T2 fired: ...", "values": {"months_trailing": 3, "total_difference": -0.04,
                                                                     "end_month": "2031-09"}}}}
    t = triggers_from_engine(eng)
    assert t["run_type"] == "quarterly" and t["rebalance_due"] is True
    assert t["triggers"][0]["trigger"] == "T2"


def test_real_phase2_and_phase3_end_to_end(log):
    """Run the actual trigger engine + optimizer, then Phase 4. Skips if they aren't importable."""
    try:
        from trigger_engine import (CheckerInputs, HoldingsInputs, MarketInputs, MomentumInputs,
                                    TechValuationInputs, evaluate)
        from optimize.adapters import states_from_engine, to_phase4_targets
        from optimize.targets import build_targets
    except Exception as exc:  # phases still in flux
        pytest.skip(f"Phase 2/3 not importable: {exc}")
    prices = json.loads((Path(__file__).parent / "fixtures" / "quarterly_t6_t2.json").read_text())
    prices = {k: p["price"] for k, p in prices["holdings"]["positions"].items()}
    dollars = {"SPMO": 66000.0, "QUAL": 84000.0, "SGOV": 24000.0, "MSFT": 6000.0, "AVGO": 5000.0,
               "TSM": 5000.0, "ANET": 4000.0, "ADBE": 5000.0, "NWSA": 3000.0, "ADSK": 3000.0,
               "SHOP": 3000.0, "FIG": 2000.0, "SCHL": 2000.0, "DUOL": 2000.0}
    as_of = dt.date(2031, 3, 31)
    inp = CheckerInputs(
        as_of=as_of,
        market=MarketInputs(t1_sp500_close=4500.0, sp500_52w_high=5000.0, t1_sma10=4800.0, asof_date=as_of),
        momentum=MomentumInputs([0.01, -0.02, 0.0], [0.02, 0.0, 0.01], ["2031-01", "2031-02", "2031-03"]),
        tech=TechValuationInputs(t4_relpb_z=1.1, rel_pb=1.5, rel_pb_12m_ago=1.4, asof_date=as_of),
        holdings=HoldingsInputs(dollars, 380000.0, as_of))
    eng = evaluate(inp)
    tr = build_targets(states_from_engine(eng))
    run = build_run_input(eng, holdings_from_values(dollars, prices), to_phase4_targets(tr),
                          data_timestamp=f"{as_of}T16:00:00-04:00", section_a_value=380000.0)
    # dates come from the engine's own asof_date / run_date fields
    assert run.asof_date == as_of and run.run_date == eng.run_date and run.run_date > as_of
    assert run.run_type == "quarterly" and run.is_quarter_end
    assert not [w for w in run.warnings if "glide" in w or "run_date" in w], run.warnings
    plan = build_trade_plan(run)
    assert plan.trades and plan.residual_cash >= 0
    fired = {t.id for t in run.driving}
    assert {"T1", "T2"} <= fired
    sgov = next(t for t in plan.trades if t.ticker == "SGOV")
    assert [t.ticker for t in plan.trades].count("SGOV") == 1
    assert sgov.side == "BUY" and "T1" in sgov.drivers
    rid = log.record_run(run, plan)
    assert log.status(rid).approval_status == "pending"


def test_engine_dates_are_read_not_derived():
    eng = {"output_version": 2, "asof_date": "2030-12-31", "run_date": "2031-01-02", "as_of": "2030-12-31",
           "rebalance_due": True, "rebalance_reasons": ["quarter-end rebalance"], "signals": {}}
    t = triggers_from_engine(eng)
    assert t["asof_date"] == "2030-12-31" and t["run_date"] == "2031-01-02"


def test_build_run_input_infers_missing_run_date(raw):
    d = raw("quarterly_t6_t2")
    eng = {"as_of": "2030-12-31", "rebalance_due": True, "rebalance_reasons": ["quarter-end rebalance"],
           "signals": {t["trigger"]: t for t in d["triggers"]}}
    run = build_run_input(eng, d["holdings"], d["targets"], data_timestamp=d["data_timestamp"])
    assert run.asof_date == dt.date(2030, 12, 31) and run.run_date == dt.date(2031, 1, 2)
    assert any("run_date not provided upstream" in w for w in run.warnings)
