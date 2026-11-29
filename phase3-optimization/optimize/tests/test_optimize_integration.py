"""Shared-config and neighbour-phase adapter tests. Other phases' files are only read."""
import copy
import importlib
import json
from datetime import date
from pathlib import Path

import pytest

from optimize import (DEFAULTS, phase4_run_fields, sleeves_of, SHARED_CONFIG_PATH, TriggerStates, build_targets, get_cfg,
                      plan_transfer, shared_overrides, states_from_engine, to_phase4_targets)
from optimize.config import BASE_TARGETS

A = pytest.approx
ROOT = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------ shared config (Phase 2's file)
@pytest.mark.skipif(not SHARED_CONFIG_PATH.exists(), reason="config/thresholds.toml not present")
def test_shared_config_agrees_with_prd_defaults():
    o = shared_overrides()
    assert o["base_targets"] == A(BASE_TARGETS)
    for k in ("name_cap", "t2_shift", "t2_mv_cap", "t3_cut_fraction", "t4_trim_fraction", "t5_reserve",
              "t5_path_start_value", "t5_path_growth", "t5_watch_fr", "t5_projection_growth", "t6_start", "t6_end"):
        assert o[k] == A(DEFAULTS[k]) if not isinstance(DEFAULTS[k], tuple) else o[k] == DEFAULTS[k], k
    assert o["t1_sgov_by_tier"] == {1: 0.35, 2: 0.50}
    assert o["t6_end_mix"] == A(DEFAULTS["t6_end_mix"])
    assert o["_shared_equity_adjustment_mode"] in ("prd_literal", "backtest")
    assert "equity_adjustment_mode" not in o            # Phase 3 owns the T1-order choice


def test_shared_config_missing_file_is_empty(tmp_path):
    assert shared_overrides(tmp_path / "nope.toml") == {}


def test_shared_config_broken_file_raises(tmp_path):
    p = tmp_path / "bad.toml"; p.write_text("[t2\nshift_points = ")
    with pytest.raises(Exception):
        shared_overrides(p)


def test_shared_config_value_flows_through(tmp_path):
    p = tmp_path / "t.toml"; p.write_text("[t1]\nsgov_defensive = 0.30\nsgov_escalation = 0.45\n")
    cfg = get_cfg({**shared_overrides(p)}, use_shared=False)
    r = build_targets(TriggerStates(run_date=date(2029, 6, 30), t1_tier=1), cfg)
    assert r.sleeves["SGOV"] == A(0.30)


# ------------------------------------------------------------------ Phase 2 adapter
ENGINE = {"version": 1, "last_as_of": "2031-01-31",
          "t1": {"stage": "escalated", "since": "2030-11-30", "entered": "2030-10-31"},
          "t2": {"active": True, "start_month": "2030-12", "end_month": "2031-06"},
          "t3": {"cuts": {
              "NWSA": {"fired_on": "2030-09-30", "failed_tests": ["eps", "roe"], "review": "confirmed", "cut_fraction": 0.5},
              "SHOP": {"fired_on": "2030-09-30", "failed_tests": ["eps", "roe"], "review": "pending", "cut_fraction": 0.5},
              "FIG": {"fired_on": "2030-09-30", "failed_tests": ["eps", "roe"], "review": "rejected", "cut_fraction": 0.5}}},
          "t4": {"active": False, "since": None}}


def test_states_from_engine_dict():
    st = states_from_engine(ENGINE)
    assert st.t1_tier == 2 and st.t2_active and not st.t4_active
    assert set(st.t3) == {"NWSA", "SHOP"} and st.t3["NWSA"].confirmed and not st.t3["SHOP"].confirmed
    r = build_targets(st)
    assert r.sleeves["SGOV"] == A(0.50)
    assert r.weights["NWSA"] < r.weights["SHOP"]          # only the confirmed name is cut
    assert r.checks["ok"]


def test_states_from_engine_bad_stage():
    e = copy.deepcopy(ENGINE); e["t1"]["stage"] = "panic"
    with pytest.raises(ValueError):
        states_from_engine(e)


def test_states_from_real_engine_state_class():
    try:
        mod = importlib.import_module("trigger_engine.state")
    except Exception as exc:  # Phase 2 still in progress
        pytest.skip(f"trigger_engine.state not importable: {exc}")
    es = mod.EngineState.from_dict(ENGINE)
    st = states_from_engine(es)
    assert st.t1_tier == 2 and st.t3["NWSA"].confirmed
    assert st.asof_date == date(2031, 1, 31)
    if "run_date" in getattr(mod.EngineState, "__dataclass_fields__", {}):
        es2 = mod.EngineState(asof_date="2030-12-31", last_as_of="2030-12-31", run_date="2031-01-02")
        st2 = states_from_engine(es2)
        assert (st2.asof_date, st2.run_date) == (date(2030, 12, 31), date(2031, 1, 2))
        assert build_targets(st2).sleeves["SGOV"] == A(0.05 + 0.30 * 2 / 27)   # research m = 35
        assert build_targets(st2, QS).sleeves["SGOV"] == A(0.11)                # quarterly_steps 2/10


# ------------------------------------------------------------------ Phase 4 adapter
def _check_roundtrip(t4):
    w = dict(t4["base_weights"])
    for a in t4["adjustments"]:
        w[a["ticker"]] = w.get(a["ticker"], 0.0) + a["delta"]
    assert w == A(t4["weights"])


def test_to_phase4_targets_shape_and_roundtrip():
    r = build_targets(TriggerStates(run_date=date(2031, 1, 2), t2_active=True, t4_active=True, t1_tier=1))
    t4 = to_phase4_targets(r)
    json.dumps(t4)
    assert t4["base"] == "glide" and t4["glide_step"] == {
        "quarter": 2, "of": 10, "fraction": A(2 / 27), "mode": "research_monthly",
        "research_month": 35, "evaluated_month": "2030-12"}     # label kept for Phase 4, fraction added
    t4q = to_phase4_targets(build_targets(TriggerStates(run_date=date(2031, 1, 2)), QS))
    assert t4q["glide_step"] == {"quarter": 2, "of": 10, "fraction": A(0.2), "mode": "quarterly_steps"}
    assert {a["trigger"] for a in t4["adjustments"]} == {"T1", "T4", "T2"}
    _check_roundtrip(t4)


def test_to_phase4_targets_ips_base():
    t4 = to_phase4_targets(build_targets(TriggerStates(run_date=date(2029, 3, 31))))
    assert t4["base"] == "ips" and t4["glide_step"] is None and t4["adjustments"] == []


def _contract():
    try:
        return importlib.import_module("recommend.contract")
    except Exception as exc:
        pytest.skip(f"recommend.contract not importable: {exc}")


QS = {"glide_mode": "quarterly_steps"}
K = 2 / 27   # research_monthly fraction for the 2031-01-02 trade (Dec 2030 close, m = 35)
G = 1 - 0.75 * K   # growth-sleeve scale: 20% -> 20% - 15% * K
# research_monthly default, 2031-01-02 with T2 active: glide 2/27, then T2.
EXPECTED_2031_01_02_T2 = {
    "SPMO": 0.35 - 0.25 * K - 0.10, "QUAL": 0.40 + 0.10 * K + 0.10, "SGOV": 0.05 + 0.30 * K,
    **{n: w * G for n, w in BASE_TARGETS.items() if n not in ("SPMO", "QUAL", "SGOV")},
}
# quarterly_steps switch (old ten-step default; what Jimmy's fixture still carries): 2/10, then T2.
EXPECTED_2031_01_02_T2_QS = {
    "SPMO": 0.20, "QUAL": 0.52, "SGOV": 0.11,
    "MSFT": 0.0255, "AVGO": 0.02125, "TSM": 0.02125, "ANET": 0.017,
    "ADBE": 0.02125, "NWSA": 0.01275, "ADSK": 0.01275, "SHOP": 0.01275,
    "FIG": 0.0085, "SCHL": 0.0085, "DUOL": 0.0085,
}


def _fixture(name):
    fx = ROOT / "recommend" / "tests" / "fixtures" / name
    if not fx.exists():
        pytest.skip(f"Phase 4 fixture {name} missing")
    return json.loads(fx.read_text())


def test_phase4_contract_accepts_our_targets_quarterly():
    c = _contract()
    d = _fixture("quarterly_t6_t2.json")
    asof = date.fromisoformat(d["data_timestamp"][:10])           # 2030-12-31 data date
    run = date.fromisoformat(d["run_date"])                       # 2031-01-02 trade date
    r = build_targets(TriggerStates(asof_date=asof, run_date=run, t2_active=True))
    assert r.weights == A(EXPECTED_2031_01_02_T2, abs=1e-12)
    assert sum(EXPECTED_2031_01_02_T2.values()) == A(1.0)
    rq = build_targets(TriggerStates(asof_date=asof, run_date=run, t2_active=True), QS)
    assert rq.weights == A(EXPECTED_2031_01_02_T2_QS, abs=1e-12)
    assert sleeves_of(rq.steps[0].weights_after) == A(
        {"SPMO": 0.30, "QUAL": 0.42, "GROWTH": 0.17, "SGOV": 0.11})
    t4 = to_phase4_targets(r)
    assert (t4["glide_step"]["quarter"], t4["glide_step"]["of"]) == (2, 10)
    assert t4["glide_step"]["fraction"] == A(K)
    assert t4["notes"]["dates"]["asof_date"] == "2030-12-31" and t4["notes"]["dates"]["run_date"] == "2031-01-02"
    d["targets"] = t4
    d.update(phase4_run_fields(r))
    assert phase4_run_fields(r) == {"run_date": "2031-01-02", "asof_date": "2030-12-31"}
    ri = c.RunInput.from_dict(d)                      # validates weights, caps, sum
    assert ri.run_date == run and ri.targets.weights == A(r.weights)
    if hasattr(ri, "asof_date"):                      # Phase 4 contract carries the data date too
        assert ri.asof_date == asof
    # asof-only gives the same trade
    assert build_targets(TriggerStates(asof_date=asof, t2_active=True)).weights == A(r.weights)


def test_phase4_fixture_still_on_quarterly_steps_values():
    # Jimmy's fixture predates the research_monthly default (2026-11-29 12:23); it matches the
    # quarterly_steps switch, not the new default. Expected divergence, reported, not edited.
    d = _fixture("quarterly_t6_t2.json")
    if d["targets"]["weights"] == A(EXPECTED_2031_01_02_T2, abs=1e-6):
        return                                         # fixture updated to the new default
    assert d["targets"]["weights"] == A(EXPECTED_2031_01_02_T2_QS, abs=1e-6)
    assert d["targets"]["glide_step"] == {"quarter": 2, "of": 10}


def test_phase4_contract_accepts_our_jan2033_transfer():
    c = _contract()
    fx = ROOT / "recommend" / "tests" / "fixtures" / "jan2033_t5_transfer.json"
    if not fx.exists():
        pytest.skip("Phase 4 fixture missing")
    d = json.loads(fx.read_text())
    run = date.fromisoformat(d["run_date"])
    asof = date.fromisoformat(d["data_timestamp"][:10])
    r = build_targets(TriggerStates(asof_date=asof, run_date=run))
    k = 26 / 27                                    # research_monthly: Dec 2032 close, m = 59 (not 1.0)
    assert r.sleeves == A({"SPMO": 0.35 - 0.25 * k, "QUAL": 0.40 + 0.10 * k, "GROWTH": 0.20 - 0.15 * k,
                           "SGOV": 0.05 + 0.30 * k})
    assert build_targets(TriggerStates(asof_date=asof, run_date=run), QS).sleeves == A(
        {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35})
    h = {k: p["shares"] * p["price"] for k, p in d["holdings"]["positions"].items()}
    h["CASH"] = d["holdings"].get("cash", 0.0)
    plan = plan_transfer(run, d["section_a_value"], h, r.weights, asof_date=asof)
    assert plan["run_date"] == d["run_date"] and plan["asof_date"] == asof.isoformat()
    assert plan["transfer"] == A(min(458_112 - d["section_a_value"], sum(h.values())))
    assert plan["funding_order"][0][0] == "SGOV"
    d["targets"] = to_phase4_targets(r, plan)
    run = c.RunInput.from_dict(d)
    assert run.targets.transfer_to_section_a == A(plan["transfer"])


def test_states_from_engine_t3_action_and_rereview():
    e = copy.deepcopy(ENGINE)
    e["t3"]["cuts"] = {
        "NWSA": {"fired_on": "2030-09-30", "failed_tests": ["eps", "roe"], "review": "confirmed", "action": "halve"},
        "SHOP": {"fired_on": "2030-09-30", "failed_tests": ["eps", "roe", "debt_ebitda"], "review": "confirmed",
                 "action": "exit", "rereview": True}}
    st = states_from_engine(e)
    assert st.t3["NWSA"].cut_fraction is None and st.t3["SHOP"].cut_fraction == 1.0
    r = build_targets(TriggerStates(run_date=date(2029, 6, 30), t3=st.t3))
    assert r.weights["NWSA"] == A(0.0075) and r.weights["SHOP"] == A(0.0)
    assert any("SHOP" in n and "look again" in n for n in r.notes) and r.checks["ok"]
    e["t3"]["cuts"]["NWSA"]["action"] = "trim"
    with pytest.raises(ValueError):
        states_from_engine(e)


# Fixtures whose targets sit on the glide and therefore change under the research_monthly default.
GLIDE_FIXTURES = {"quarterly_t6_t2.json", "monthly_active_hold.json", "jan2033_t5_transfer.json"}


@pytest.mark.parametrize("mode", ["backtest", "prd_literal"])
@pytest.mark.parametrize("gmode", ["research_monthly", "quarterly_steps"])
def test_all_phase4_fixtures_reproduced(mode, gmode):
    """Rebuild every recommend/ fixture's target weights from its trigger statuses and dates.
    None has T1 and T2 active together, so the T1-order mode does not move them. Under
    quarterly_steps (the glide the fixtures were built with) all match; under research_monthly
    exactly the glide fixtures differ."""
    import glob
    from optimize import T3Name
    files = sorted(glob.glob(str(ROOT / "recommend" / "tests" / "fixtures" / "*.json")))
    if not files:
        pytest.skip("no Phase 4 fixtures")
    for f in files:
        d = json.loads(Path(f).read_text())
        trig = {(x.get("id") or x.get("trigger")).upper(): x for x in d["triggers"]}
        on = lambda k: trig.get(k, {}).get("status") in ("fired", "active")
        tw = d["targets"]["weights"]
        t1 = (2 if tw["SGOV"] >= 0.5 - 1e-9 else 1) if on("T1") else 0
        t3 = {a["ticker"]: T3Name(2, True) for a in d["targets"].get("adjustments", [])
              if a["trigger"] == "T3" and a["delta"] < 0}
        asof = d.get("asof_date") or d["data_timestamp"][:10]
        st = TriggerStates(asof_date=date.fromisoformat(asof), run_date=date.fromisoformat(d["run_date"]),
                           t1_tier=t1, t2_active=on("T2"), t4_active=on("T4"), t3=t3)
        assert not (st.t1_tier and st.t2_active), f"{f}: T1+T2 fixture - mode would matter"
        r = build_targets(st, {"equity_adjustment_mode": mode, "glide_mode": gmode})
        same = r.weights == A(tw, abs=1e-6)
        if gmode == "research_monthly" and Path(f).name in GLIDE_FIXTURES:
            # known divergence until Jimmy regenerates: the fixture must then still be the quarterly_steps answer
            assert same or build_targets(st, {"equity_adjustment_mode": mode, "glide_mode": "quarterly_steps"}
                                         ).weights == A(tw, abs=1e-6), Path(f).name
        else:
            assert same, Path(f).name
