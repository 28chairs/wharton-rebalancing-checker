import datetime as dt

from trigger_engine import (CheckerInputs, EngineState, FundamentalsInput, HoldingsInputs, MarketInputs,
                            MomentumInputs, TechValuationInputs, evaluate)
from trigger_engine.state import T1State, T2State, T4State

LOUD = dict(market=MarketInputs(80.0, 100.0, 95.0, None, 0.20),
            momentum=MomentumInputs([0.0] * 3, [0.02] * 3),
            fundamentals={"NWSA": FundamentalsInput(0.5, 1.0, 0.1, 0.2, 2.0, 1.0, filing_date=dt.date(2033, 1, 10))},
            tech=TechValuationInputs(3.0, t4_relpb_d12=0.5),
            holdings=HoldingsInputs({"SGOV": 1.0}, 100000.0))


def test_incomplete_month_fires_nothing(cfg):
    r = evaluate(CheckerInputs(as_of=dt.date(2033, 1, 31), month_complete=False, **LOUD), None, cfg)
    assert r.fired == [] and r.changed == [] and r.state == EngineState()
    assert all(s.status == "skipped" and not s.active for s in r.signals.values())
    assert "month_complete=False" in r.warnings[0]


def test_incomplete_month_keeps_existing_state(cfg):
    s = EngineState(last_as_of="2031-02-28", t1=T1State("defensive", "2031-02-28", "2031-02-28"),
                    t2=T2State(True, "2031-01", "2031-07"), t4=T4State(True, "2030-12-31"))
    r = evaluate(CheckerInputs(as_of=dt.date(2031, 3, 31), month_complete=False,
                               market=MarketInputs(99.0, 100.0, 90.0)), s, cfg)
    assert r.state == s                       # no redeploy on an incomplete month
    assert r.signals["T1"].values["carried_active"] is True


def test_same_inputs_complete_month_do_fire(cfg):
    r = evaluate(CheckerInputs(as_of=dt.date(2033, 1, 31), month_complete=True, **LOUD), None, cfg)
    assert {"T1", "T2", "T4", "T5", "T6"} <= set(r.fired)
