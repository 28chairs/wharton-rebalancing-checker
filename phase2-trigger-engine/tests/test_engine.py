import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from trigger_engine import (CheckerInputs, EngineState, FundamentalsInput, HoldingsInputs, MarketInputs,
                            MomentumInputs, TechValuationInputs, evaluate)

ROOT = Path(__file__).resolve().parent.parent


def run(as_of, state=None, **kw):
    return evaluate(CheckerInputs(as_of=as_of, **kw), state)


def test_output_contract_quiet_month(cfg):
    r = run(dt.date(2029, 4, 30), market=MarketInputs(97.0, 100.0, 95.0),
            momentum=MomentumInputs([0.01] * 3, [0.01] * 3), tech=TechValuationInputs(1.13, 0.985, 1.0))
    d = r.to_dict()
    assert set(d["signals"]) == {"T1", "T2", "T3", "T4", "T5", "T6"}
    for s in d["signals"].values():
        assert set(s) == {"trigger", "status", "active", "state_changed", "reason", "values"} and s["reason"]
    assert d["fired"] == [] and d["changed"] == []
    assert "target_weights" not in d          # weights are Phase 3's job
    json.dumps(d)


def test_multi_month_cycle_and_priority_order(cfg):
    s = None
    r = run(dt.date(2030, 12, 31), s, market=MarketInputs(88.0, 100.0, 95.0),
            momentum=MomentumInputs([0.0] * 3, [0.01] * 3), tech=TechValuationInputs(2.4, 1.3, 1.0))
    assert r.fired == ["T6", "T1", "T4", "T2"] and r.changed == ["T6", "T1", "T4", "T2"]
    s = r.state
    r = run(dt.date(2031, 1, 31), s, market=MarketInputs(84.0, 100.0, 92.0),
            holdings=HoldingsInputs({"SGOV": 1.0}, 400000.0))
    assert r.signals["T1"].status == "fired" and r.state.t1.stage == "escalated"
    assert r.signals["T2"].status == "active" and r.signals["T4"].status == "skipped"
    assert r.state.t4.active        # skipped keeps state
    assert r.signals["T5"].status == "not_fired"
    r = run(dt.date(2031, 2, 28), r.state, market=MarketInputs(93.0, 100.0, 91.0),
            tech=TechValuationInputs(0.4, None, None))
    assert r.signals["T1"].status == "released" and r.signals["T4"].status == "released"
    assert r.fired == ["T6", "T2"]


def test_state_json_resume_equals_in_memory(cfg):
    a = run(dt.date(2029, 1, 31), market=MarketInputs(88.0, 100.0, 95.0))
    resumed = EngineState.from_json(a.state.to_json())
    nxt = dict(as_of=dt.date(2029, 2, 28), market=MarketInputs(96.0, 100.0, 94.0))
    assert run(state=a.state, **nxt).to_dict() == run(state=resumed, **nxt).to_dict()


def test_t3_gate_through_engine(cfg):
    f = FundamentalsInput(1.03, 2.07, 0.067, 0.134, 1.79, 2.08, filing_date=dt.date(2029, 2, 1))
    r = run(dt.date(2029, 2, 28), fundamentals={"NWSA": f})
    assert r.signals["T3"].status == "pending_review" and "T3" not in r.fired
    r = run(dt.date(2029, 3, 31), r.state, t3_reviews={"NWSA": True})
    assert "T3" in r.fired and r.state.t3.cuts["NWSA"].review == "confirmed"


def test_section_a_never_traded(cfg):
    r = run(dt.date(2033, 1, 31), holdings=HoldingsInputs({"SGOV": 60000.0, "QUAL": 140000.0}, 400000.0))
    t5 = r.signals["T5"]
    assert t5.status == "fired" and t5.values["transfer"] == 58112.0
    assert "Section A" in t5.reason and "separate" in t5.reason


def test_cli(tmp_path, cfg):
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps(CheckerInputs(as_of=dt.date(2029, 3, 31),
                                            market=MarketInputs(85.0, 100.0, 95.0)).to_dict()))
    st = tmp_path / "state.json"
    out = subprocess.run([sys.executable, "-m", "trigger_engine", "--inputs", str(inp), "--state", str(st),
                          "--write-state"], cwd=ROOT, capture_output=True, text=True, check=True)
    d = json.loads(out.stdout)
    assert d["signals"]["T1"]["status"] == "fired"
    assert EngineState.from_json(st.read_text()).t1.stage == "escalated"
