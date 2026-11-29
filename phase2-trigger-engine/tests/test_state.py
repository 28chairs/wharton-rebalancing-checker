import datetime as dt
import json

import pytest

from trigger_engine.state import EngineState, T1State, T2State, T3Cut, T3State, T4State

# Same dict shape optimize/tests/test_integration.py uses (Phase 3 adapter contract).
ENGINE = {"version": 1, "last_as_of": "2031-01-31",
          "t1": {"stage": "escalated", "since": "2030-11-30", "entered": "2030-10-31"},
          "t2": {"active": True, "start_month": "2030-12", "end_month": "2031-06"},
          "t3": {"cuts": {"NWSA": {"fired_on": "2030-09-30", "failed_tests": ["eps", "roe"],
                                   "review": "confirmed", "cut_fraction": 0.5}}},
          "t4": {"active": False, "since": None}}


def test_round_trip_json():
    s = EngineState(last_as_of="2031-01-31", t1=T1State("escalated", "2030-11-30", "2030-10-31"),
                    t2=T2State(True, "2030-12", "2031-06"),
                    t3=T3State({"NWSA": T3Cut("2030-09-30", ("eps", "roe"), "confirmed", 0.5)}),
                    t4=T4State(True, "2030-05-31"))
    assert EngineState.from_json(s.to_json()) == s
    assert json.loads(s.to_json())["t3"]["cuts"]["NWSA"]["failed_tests"] == ["eps", "roe"]


def test_adapter_dict_shape_round_trips():
    s = EngineState.from_dict(ENGINE)          # old dicts without asof_date/run_date still load
    d = s.to_dict()
    assert {k: d[k] for k in ENGINE if k != "t3"} == {k: v for k, v in ENGINE.items() if k != "t3"}
    for n, c in ENGINE["t3"]["cuts"].items():
        assert {k: d["t3"]["cuts"][n][k] for k in c} == c
    assert d["t3"]["cuts"]["NWSA"]["action"] == "halve" and d["t3"]["cleared"] == {}
    assert d["asof_date"] == "2031-01-31" and d["run_date"] is None


def test_dates_round_trip():
    s = EngineState(last_as_of="2030-12-31", asof_date="2030-12-31", run_date="2031-01-02")
    assert EngineState.from_json(s.to_json()) == s


def test_default_state():
    s = EngineState()
    assert s.to_dict()["t1"]["stage"] == "normal" and not s.t2.active and not s.t4.active


def test_bad_version_and_stage():
    with pytest.raises(ValueError):
        EngineState.from_dict({**ENGINE, "version": 99})
    with pytest.raises(ValueError):
        EngineState.from_dict({**ENGINE, "t1": {"stage": "panic"}})


def test_phase3_adapter_accepts_state():
    adapters = pytest.importorskip("optimize.adapters")
    from trigger_engine.trading_calendar import next_trading_day
    asof = dt.date(2031, 1, 31)
    st = adapters.states_from_engine(EngineState.from_dict(ENGINE), asof_date=asof,
                                     run_date=next_trading_day(asof))
    assert st.t1_tier == 2 and st.t2_active and st.t3["NWSA"].confirmed


def test_phase3_adapter_reads_dates_from_state(recwarn):
    adapters = pytest.importorskip("optimize.adapters")
    es = EngineState.from_dict({**ENGINE, "asof_date": "2031-01-31", "run_date": "2031-02-03"})
    st = adapters.states_from_engine(es)
    assert st.t1_tier == 2
    assert not [w for w in recwarn if issubclass(w.category, DeprecationWarning)]
