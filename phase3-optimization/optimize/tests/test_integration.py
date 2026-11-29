"""Shared-config and neighbour-phase adapter tests. Other phases' files are only read."""
import copy
import importlib
import json
from datetime import date
from pathlib import Path

import pytest

from optimize import (DEFAULTS, SHARED_CONFIG_PATH, TriggerStates, build_targets, get_cfg,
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
    assert o["equity_adjustment_mode"] in ("prd_literal", "backtest")


def test_shared_config_missing_file_is_empty(tmp_path):
    assert shared_overrides(tmp_path / "nope.toml") == {}


def test_shared_config_broken_file_raises(tmp_path):
    p = tmp_path / "bad.toml"; p.write_text("[t2\nshift_points = ")
    with pytest.raises(Exception):
        shared_overrides(p)


def test_shared_config_value_flows_through(tmp_path):
    p = tmp_path / "t.toml"; p.write_text("[t1]\nsgov_defensive = 0.30\nsgov_escalation = 0.45\n")
    cfg = get_cfg({**shared_overrides(p)}, use_shared=False)
    r = build_targets(TriggerStates(as_of=date(2029, 6, 30), t1_tier=1), cfg)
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
    st = states_from_engine(ENGINE, date(2031, 1, 31))
    assert st.t1_tier == 2 and st.t2_active and not st.t4_active
    assert set(st.t3) == {"NWSA", "SHOP"} and st.t3["NWSA"].confirmed and not st.t3["SHOP"].confirmed
    r = build_targets(st)
    assert r.sleeves["SGOV"] == A(0.50)
    assert r.weights["NWSA"] < r.weights["SHOP"]          # only the confirmed name is cut
    assert r.checks["ok"]


def test_states_from_engine_bad_stage():
    e = copy.deepcopy(ENGINE); e["t1"]["stage"] = "panic"
    with pytest.raises(ValueError):
        states_from_engine(e, date(2031, 1, 31))


def test_states_from_real_engine_state_class():
    try:
        mod = importlib.import_module("trigger_engine.state")
    except Exception as exc:  # Phase 2 still in progress
        pytest.skip(f"trigger_engine.state not importable: {exc}")
    es = mod.EngineState.from_dict(ENGINE)
    st = states_from_engine(es, date(2031, 1, 31))
    assert st.t1_tier == 2 and st.t3["NWSA"].confirmed


# ------------------------------------------------------------------ Phase 4 adapter
def _check_roundtrip(t4):
    w = dict(t4["base_weights"])
    for a in t4["adjustments"]:
        w[a["ticker"]] = w.get(a["ticker"], 0.0) + a["delta"]
    assert w == A(t4["weights"])


def test_to_phase4_targets_shape_and_roundtrip():
    r = build_targets(TriggerStates(as_of=date(2031, 1, 2), t2_active=True, t4_active=True, t1_tier=1))
    t4 = to_phase4_targets(r)
    json.dumps(t4)
    assert t4["base"] == "glide" and t4["glide_step"] == {"quarter": 2, "of": 10}   # ten-step default
    assert {a["trigger"] for a in t4["adjustments"]} == {"T1", "T4", "T2"}
    _check_roundtrip(t4)


def test_to_phase4_targets_ips_base():
    t4 = to_phase4_targets(build_targets(TriggerStates(as_of=date(2029, 3, 31))))
    assert t4["base"] == "ips" and t4["glide_step"] is None and t4["adjustments"] == []


def _contract():
    try:
        return importlib.import_module("recommend.contract")
    except Exception as exc:
        pytest.skip(f"recommend.contract not importable: {exc}")


# New default (ten-step glide) for 2031-01-02 with T2 active: glide step 2 of 10, then T2.
EXPECTED_2031_01_02_T2 = {
    "SPMO": 0.20, "QUAL": 0.52, "SGOV": 0.11,
    "MSFT": 0.0255, "AVGO": 0.02125, "TSM": 0.02125, "ANET": 0.017,
    "ADBE": 0.02125, "NWSA": 0.01275, "ADSK": 0.01275, "SHOP": 0.01275,
    "FIG": 0.0085, "SCHL": 0.0085, "DUOL": 0.0085,
}


def test_phase4_contract_accepts_our_targets_quarterly():
    c = _contract()
    fx = ROOT / "recommend" / "tests" / "fixtures" / "quarterly_t6_t2.json"
    if not fx.exists():
        pytest.skip("Phase 4 fixture missing")
    d = json.loads(fx.read_text())
    jimmy_weights = d["targets"]["weights"]
    r = build_targets(TriggerStates(as_of=date.fromisoformat(d["run_date"]), t2_active=True))
    assert r.weights == A(EXPECTED_2031_01_02_T2, abs=1e-12)
    d["targets"] = to_phase4_targets(r)
    run = c.RunInput.from_dict(d)                      # validates weights, caps, sum
    assert run.targets.weights == A(r.weights)
    # The old nine-step counting still reproduces Jimmy's hand-built fixture (2/9 glide + T2).
    r9 = build_targets(TriggerStates(as_of=date(2031, 1, 2), t2_active=True),
                       {"t6_convention": "nine_step_ends_q4_2032"})
    assert r9.weights == A(jimmy_weights, abs=1e-6)


@pytest.mark.xfail(reason="EXPECTED DIVERGENCE: Jimmy's quarterly_t6_t2.json was built on the old 9-step "
                          "glide (2/9 at 2031-01-02). Pending his update to the ten-step values.", strict=False)
def test_phase4_fixture_matches_new_default_glide():
    fx = ROOT / "recommend" / "tests" / "fixtures" / "quarterly_t6_t2.json"
    if not fx.exists():
        pytest.skip("Phase 4 fixture missing")
    d = json.loads(fx.read_text())
    assert d["targets"]["weights"] == A(EXPECTED_2031_01_02_T2, abs=1e-6)
    assert d["targets"]["glide_step"] == {"quarter": 2, "of": 10}


def test_phase4_contract_accepts_our_jan2033_transfer():
    c = _contract()
    fx = ROOT / "recommend" / "tests" / "fixtures" / "jan2033_t5_transfer.json"
    if not fx.exists():
        pytest.skip("Phase 4 fixture missing")
    d = json.loads(fx.read_text())
    as_of = date.fromisoformat(d["run_date"])
    r = build_targets(TriggerStates(as_of=as_of))
    h = {k: p["shares"] * p["price"] for k, p in d["holdings"]["positions"].items()}
    h["CASH"] = d["holdings"].get("cash", 0.0)
    plan = plan_transfer(as_of, d["section_a_value"], h, r.weights)
    assert plan["transfer"] == A(min(458_112 - d["section_a_value"], sum(h.values())))
    assert plan["funding_order"][0][0] == "SGOV"
    d["targets"] = to_phase4_targets(r, plan)
    run = c.RunInput.from_dict(d)
    assert run.targets.transfer_to_section_a == A(plan["transfer"])
