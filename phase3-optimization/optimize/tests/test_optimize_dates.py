"""Date convention: asof_date = data date, run_date = next trading day (trade date)."""
import warnings
from datetime import date

import pytest

from optimize import (TriggerStates, build_targets, glide_step, glide_step_for_asof, plan_transfer,
                      sleeves_of, states_from_engine, to_phase4_targets)

A = pytest.approx
QS = {"glide_mode": "quarterly_steps"}

# (asof_date, run_date, glide quarter label) - the label is the same in every glide_mode.
# run_date = next trading day.
TABLE = [
    (date(2030, 6, 30), date(2030, 7, 1), 0),
    (date(2030, 8, 31), date(2030, 9, 3), 0),     # monthly run, still pre-glide
    (date(2030, 9, 30), date(2030, 10, 1), 1),    # Q4 2030 first move
    (date(2030, 10, 31), date(2030, 11, 1), 1),
    (date(2030, 12, 31), date(2031, 1, 2), 2),
    (date(2031, 1, 31), date(2031, 2, 3), 2),
    (date(2031, 3, 31), date(2031, 4, 1), 3),
    (date(2031, 6, 30), date(2031, 7, 1), 4),
    (date(2031, 9, 30), date(2031, 10, 1), 5),
    (date(2031, 12, 31), date(2032, 1, 2), 6),
    (date(2032, 3, 31), date(2032, 4, 1), 7),
    (date(2032, 6, 30), date(2032, 7, 1), 8),
    (date(2032, 9, 30), date(2032, 10, 1), 9),
    (date(2032, 12, 31), date(2033, 1, 3), 10),   # January 2033 trade = 10/50/5/35
    (date(2033, 1, 31), date(2033, 2, 1), 10),
]


@pytest.mark.parametrize("asof,run,step", TABLE)
def test_asof_and_run_date_give_the_same_step(asof, run, step):
    assert glide_step_for_asof(asof) == step
    assert glide_step(run) == step                      # unchanged trade-date behaviour
    w = [build_targets(TriggerStates(**kw)).weights
         for kw in ({"asof_date": asof}, {"run_date": run}, {"asof_date": asof, "run_date": run})]
    assert w[0] == A(w[1]) and w[1] == A(w[2])


def test_quarter_end_asof_gives_next_quarter_step():
    # the data date 2030-12-31 is in Q4 2030, but the trade is in Q1 2031 -> 2/10, not 1/10
    r = build_targets(TriggerStates(asof_date=date(2030, 12, 31)))
    assert r.run_date == date(2031, 1, 2) and r.asof_date == date(2030, 12, 31)   # NYSE: Jan 1 closed
    assert r.glide["quarter"] == 2 and r.glide["fraction"] == A(2 / 27)           # research_monthly default
    assert r.sleeves == A({"SPMO": 0.35 - 0.25 * 2 / 27, "QUAL": 0.40 + 0.10 * 2 / 27,
                           "GROWTH": 0.20 - 0.15 * 2 / 27, "SGOV": 0.05 + 0.30 * 2 / 27})
    r = build_targets(TriggerStates(asof_date=date(2030, 12, 31)), QS)
    assert r.sleeves == A({"SPMO": 0.30, "QUAL": 0.42, "GROWTH": 0.17, "SGOV": 0.11})


def test_january_2033_trading_end_mix():
    # quarterly_steps: exactly 10/50/5/35
    r = build_targets(TriggerStates(asof_date=date(2032, 12, 31), run_date=date(2033, 1, 3)), QS)
    assert r.sleeves == A({"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35})
    assert "quarter 10 of 10" in r.steps[0].description
    # research_monthly default: 26/27 (research's last rebalance is the Dec 2032 close, m = 59), reported
    r = build_targets(TriggerStates(asof_date=date(2032, 12, 31), run_date=date(2033, 1, 3)))
    assert r.glide["fraction"] == A(26 / 27) and r.sleeves["SGOV"] == A(0.05 + 0.30 * 26 / 27)
    assert any("not fully reached" in n for n in r.notes)


def test_inconsistent_dates_refused():
    with pytest.raises(ValueError):          # run before data
        TriggerStates(asof_date=date(2031, 1, 31), run_date=date(2031, 1, 2))
    with pytest.raises(ValueError):          # stale data: Nov data traded in Q1 -> steps differ
        TriggerStates(asof_date=date(2030, 11, 30), run_date=date(2031, 1, 2))
    with pytest.raises(ValueError):
        TriggerStates()


def test_deprecated_as_of_alias_means_trade_date():
    with pytest.warns(DeprecationWarning):
        st = TriggerStates(as_of=date(2031, 1, 2))
    assert st.run_date == date(2031, 1, 2) and st.as_of is None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = build_targets(TriggerStates(as_of=date(2031, 1, 2)))
        assert r.as_of == date(2031, 1, 2)    # deprecated read alias = run_date
        with pytest.raises(ValueError):
            TriggerStates(as_of=date(2031, 1, 2), run_date=date(2031, 1, 3))
    assert TriggerStates.from_dict({"run_date": "2031-01-02"}).run_date == date(2031, 1, 2)
    assert TriggerStates.from_dict({"asof_date": "2030-12-31T16:00:00-05:00"}).asof_date == date(2030, 12, 31)


# ------------------------------------------------------------------ T5 gate = trade date
def _h():
    tgt = build_targets(TriggerStates(run_date=date(2033, 1, 3))).weights
    return tgt, {k: 200_000 * v for k, v in tgt.items()}


def test_t5_gate_uses_trade_date_from_asof():
    tgt, h = _h()
    p = plan_transfer(None, 400_000, h, tgt, asof_date=date(2032, 12, 31))   # trade date 2033-01-01
    assert p["transfer"] == A(58_112) and p["run_date"] == "2033-01-03" and p["asof_date"] == "2032-12-31"
    p = plan_transfer(date(2033, 1, 3), 400_000, h, tgt, asof_date=date(2032, 12, 31))
    assert p["run_date"] == "2033-01-03"


def test_t5_gate_refuses_by_trade_date():
    tgt, h = _h()
    with pytest.raises(ValueError):          # data date 2032-11-30 -> trade in Dec 2032
        plan_transfer(None, 400_000, h, tgt, asof_date=date(2032, 11, 30))
    with pytest.raises(ValueError):          # data date in January 2033, trade in February
        plan_transfer(None, 400_000, h, tgt, asof_date=date(2033, 1, 31))
    with pytest.raises(ValueError):
        plan_transfer(date(2032, 12, 31), 400_000, h, tgt)


# ------------------------------------------------------------------ Phase 2 mapping
STATE = {"version": 1, "last_as_of": "2030-12-31", "t1": {"stage": "normal"}, "t2": {"active": True},
         "t3": {"cuts": {}}, "t4": {"active": False}}


def test_engine_state_last_as_of_is_asof_date():
    st = states_from_engine(STATE, run_date=date(2031, 1, 2))
    assert st.asof_date == date(2030, 12, 31) and st.run_date == date(2031, 1, 2)
    assert build_targets(st).sleeves["SGOV"] == A(0.05 + 0.30 * 2 / 27)
    assert build_targets(st, QS).sleeves["SGOV"] == A(0.11)


def test_engine_result_dict_as_of_is_asof_date():
    res = {"output_version": 2, "as_of": "2030-12-31", "state": STATE, "signals": {}}
    st = states_from_engine(res)
    assert st.asof_date == date(2030, 12, 31) and st.trade_date == date(2031, 1, 2)
    with pytest.raises(ValueError):
        states_from_engine(res, asof_date=date(2030, 11, 30))     # explicit asof disagrees with Phase 2


STATE_V2 = {**STATE, "asof_date": "2030-12-31", "run_date": "2031-01-02"}


def test_engine_state_dates_read_from_state():
    st = states_from_engine(STATE_V2)
    assert (st.asof_date, st.run_date) == (date(2030, 12, 31), date(2031, 1, 2))
    res = {"asof_date": "2030-12-31", "run_date": "2031-01-02", "as_of": "2030-12-31", "state": STATE_V2}
    st = states_from_engine(res)
    assert (st.asof_date, st.run_date) == (date(2030, 12, 31), date(2031, 1, 2))
    with pytest.raises(ValueError):
        states_from_engine(STATE_V2, run_date=date(2031, 1, 3))   # disagrees with Phase 2


def test_engine_state_jan_2033():
    st = states_from_engine({**STATE, "asof_date": "2032-12-31", "run_date": "2033-01-03", "t2": {"active": False}})
    assert build_targets(st, QS).sleeves == A({"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35})
    assert build_targets(st).glide["fraction"] == A(26 / 27)


def test_states_from_engine_as_of_is_deprecated_fallback():
    with pytest.warns(DeprecationWarning):
        st = states_from_engine({**STATE, "last_as_of": None}, date(2030, 12, 31))
    assert st.asof_date == date(2030, 12, 31) and st.trade_date == date(2031, 1, 2)
    with pytest.warns(DeprecationWarning):                        # agrees with the state: fine
        assert states_from_engine(STATE_V2, date(2030, 12, 31)).run_date == date(2031, 1, 2)
    with pytest.warns(DeprecationWarning), pytest.raises(ValueError):
        states_from_engine(STATE_V2, date(2030, 11, 30))


def test_phase4_dates_in_notes():
    r = build_targets(TriggerStates(asof_date=date(2030, 12, 31), run_date=date(2031, 1, 2)))
    t = to_phase4_targets(r)
    assert t["notes"]["dates"]["asof_date"] == "2030-12-31" and t["notes"]["dates"]["run_date"] == "2031-01-02"


def test_normal_path_reads_state_dates_without_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        st = states_from_engine(STATE_V2)
    assert (st.asof_date, st.run_date) == (date(2030, 12, 31), date(2031, 1, 2))


def test_state_dates_breaking_convention_raise():
    for asof, run in (("2030-11-30", "2031-01-02"),     # next trading day 2030-12-03 is Q4, run in Q1
                      ("2031-01-31", "2031-01-02"),     # run before data
                      ("2030-12-31", "2031-04-01")):    # trade quarter skipped
        with pytest.raises(ValueError):
            states_from_engine({**STATE, "asof_date": asof, "last_as_of": asof, "run_date": run})


def test_last_trading_day_asof_maps_to_next_quarter():
    # Phase 1 / Phase 4 fixtures use the last trading day (e.g. Fri 2029-03-30, Good Friday 2029)
    st = TriggerStates(asof_date=date(2029, 3, 30), run_date=date(2029, 4, 2))
    assert st.trade_date == date(2029, 4, 2)
    assert TriggerStates(asof_date=date(2029, 3, 29)).trade_date == date(2029, 4, 2)  # Good Friday skipped
    assert glide_step_for_asof(date(2030, 9, 27)) == 0        # Fri 09-27 -> next trading day Mon 09-30, still Q3
