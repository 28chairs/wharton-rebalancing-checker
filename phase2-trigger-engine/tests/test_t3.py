import datetime as dt
from dataclasses import replace

from trigger_engine.inputs import FundamentalsInput
from trigger_engine.rules import evaluate_t3, t3_tests
from trigger_engine.state import T3Cut, T3State

D = dt.date(2029, 2, 28)
EMPTY = T3State()

# From backtest/t3_snapshot.csv (FY figures; ROE as fraction)
NWSA = FundamentalsInput(1.03, 2.07, 0.06720619282195636, 0.06720619282195636 + 0.067282067948501805,
                         1.791641057160418, 1.791641057160418 + 0.2860974587406422)
ADSK = FundamentalsInput(5.23, 5.12, 0.3691297208538588, 0.3691297208538588 + 0.05513582664709505,
                         1.3745600804424334, 1.3745600804424334 + 0.2774734896027571)
FIG = FundamentalsInput(-3.71, -1.501905, -0.8277698010314827, -0.8277698010314827 + 0.27483121020468037,
                        -0.04586767362453848, -0.04586767362453848 + 0.012788898539513267)


def f(eps_chg=0.0, roe_pts=0.0, lev_chg=0.0):
    return FundamentalsInput(1.0 + eps_chg, 1.0, 0.20 + roe_pts, 0.20, 1.0 + lev_chg, 1.0)


def test_snapshot_fires_pending_review(cfg):
    o = evaluate_t3({"NWSA": NWSA, "ADSK": ADSK}, {}, EMPTY, cfg, D)
    assert o.result.status == "pending_review" and not o.result.active
    assert set(o.state.cuts) == {"NWSA"}
    assert o.state.cuts["NWSA"].failed_tests == ("eps", "roe") and o.state.cuts["NWSA"].review == "pending"
    assert o.result.values["names"]["ADSK"]["failed"] == 1
    assert "awaiting a person's confirmation" in o.result.reason


def test_not_fired_one_of_three(cfg):
    o = evaluate_t3({"ADSK": ADSK}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired" and o.state == EMPTY


def test_exact_thresholds_do_not_fail(cfg):
    # "more than" in all three tests -> exact values do not fail
    assert t3_tests(f(-0.10, -0.03, 0.5), cfg) == {"eps": False, "roe": False, "debt_ebitda": False}
    assert t3_tests(f(-0.1001, -0.0301, 0.5001), cfg) == {"eps": True, "roe": True, "debt_ebitda": True}
    o = evaluate_t3({"MSFT": f(-0.10, -0.03, 0.5)}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired"
    o = evaluate_t3({"MSFT": f(-0.11, -0.031, 0.5)}, {}, EMPTY, cfg, D)
    assert o.state.cuts["MSFT"].failed_tests == ("eps", "roe")


def test_negative_prior_eps_not_evaluable(cfg):
    t = t3_tests(FIG, cfg)
    assert t == {"eps": None, "roe": True, "debt_ebitda": False}
    # decision: fires only with 2 failures among EVALUABLE tests -> FIG (1 of 2 evaluable) does not fire
    o = evaluate_t3({"FIG": FIG}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired" and o.state == EMPTY
    assert o.result.values["names"]["FIG"]["evaluable"] == 2
    assert any("FIG eps: prior EPS is zero or negative" in x for x in o.result.values["not_evaluable"])
    assert "not evaluable" in o.result.reason


def test_missing_debt_line_not_evaluable(cfg):
    # ANET has no debt line: Debt/EBITDA test not evaluable, logged
    anet = FundamentalsInput(2.75, 2.23, 0.2838, 0.2853, None, None)
    o = evaluate_t3({"ANET": anet}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired"
    assert o.result.values["names"]["ANET"]["tests"]["debt_ebitda"] is None
    assert o.result.values["not_evaluable"] == ["ANET debt_ebitda: debt or EBITDA line missing (or EBITDA <= 0)"]


def test_two_fails_among_two_evaluable_fires(cfg):
    x = FundamentalsInput(0.8, 1.0, 0.10, 0.20, None, None)
    o = evaluate_t3({"SHOP": x}, {}, EMPTY, cfg, D)
    assert o.state.cuts["SHOP"].failed_tests == ("eps", "roe")


def test_one_evaluable_test_never_fires(cfg):
    x = FundamentalsInput(0.5, 1.0, None, None, None, None)
    o = evaluate_t3({"SHOP": x}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired" and len(o.result.values["not_evaluable"]) == 2
    # an existing cut is restored when the new annual data no longer shows 2 evaluable failures
    s = T3State({"SHOP": T3Cut("2028-11-30", ("eps", "roe"), "confirmed", 0.5)})
    o = evaluate_t3({"SHOP": x}, {}, s, cfg, D)
    assert o.result.status == "released" and "SHOP" not in o.state.cuts


def test_quarterly_yoy_is_early_warning_only(cfg):
    q = FundamentalsInput(0.5, 1.0, 0.10, 0.20, 2.0, 1.0, basis="quarterly_yoy")
    o = evaluate_t3(None, {}, EMPTY, cfg, D, quarterly={"SHOP": q})
    assert o.state == EMPTY and not o.result.active and o.result.status == "not_scheduled"
    assert o.result.values["early_warning_names"] == ["SHOP"] and "early warning" in o.result.reason
    # quarterly figures passed in the annual slot are also not allowed to fire
    o = evaluate_t3({"SHOP": q}, {}, EMPTY, cfg, D)
    assert o.state == EMPTY and o.result.values["early_warning_names"] == ["SHOP"]


def test_review_confirm_and_reject(cfg):
    s = evaluate_t3({"NWSA": NWSA}, {}, EMPTY, cfg, D).state
    ok = evaluate_t3(None, {"NWSA": True}, s, cfg, dt.date(2029, 3, 31))
    assert ok.result.status == "fired" and ok.result.active and ok.state.cuts["NWSA"].review == "confirmed"
    assert ok.result.state_changed
    no = evaluate_t3(None, {"NWSA": False}, s, cfg, dt.date(2029, 3, 31))
    assert not no.result.active and no.state.cuts["NWSA"].review == "rejected"


def test_cut_holds_between_updates_and_restores(cfg):
    s = T3State({"NWSA": T3Cut("2029-02-28", ("eps", "roe"), "confirmed", 0.5)})
    o = evaluate_t3(None, {}, s, cfg, dt.date(2029, 3, 31))
    assert o.result.status == "active" and o.state == s
    # same failures in new data keep the confirmation
    o = evaluate_t3({"NWSA": NWSA}, {}, s, cfg, dt.date(2029, 5, 31))
    assert o.state.cuts["NWSA"].review == "confirmed" and o.result.status == "active"
    # different failed tests reset the review
    o2 = evaluate_t3({"NWSA": f(-0.2, 0.0, 0.6)}, {}, s, cfg, dt.date(2029, 5, 31))
    assert o2.state.cuts["NWSA"].review == "pending" and not o2.result.active
    # recovery restores
    o3 = evaluate_t3({"NWSA": f(0.05, 0.0, 0.0)}, {}, s, cfg, dt.date(2029, 8, 31))
    assert o3.result.status == "released" and o3.state == T3State() and o3.result.state_changed


def test_all_three_fail_records_tests_not_cut_size(cfg):
    # Phase 3 sizes the cut (cut_fraction_all_three_fail in thresholds.toml); Phase 2 records the failures only
    o = evaluate_t3({"SHOP": f(-0.5, -0.1, 1.0)}, {}, EMPTY, cfg, D)
    assert o.state.cuts["SHOP"].failed_tests == ("eps", "roe", "debt_ebitda")
    assert o.state.cuts["SHOP"].cut_fraction is None


def test_non_sleeve_name_ignored(cfg):
    o = evaluate_t3({"QUAL": f(-0.5, -0.1, 1.0)}, {}, EMPTY, cfg, D)
    assert o.state == EMPTY and o.result.values["notes"]


def test_no_new_fundamentals(cfg):
    o = evaluate_t3(None, {}, EMPTY, cfg, D)
    assert o.result.status == "not_scheduled" and not o.result.active
