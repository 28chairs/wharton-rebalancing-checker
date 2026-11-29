import datetime as dt
from dataclasses import replace

import pytest

from trigger_engine.inputs import FundamentalsInput
from trigger_engine.rules import evaluate_t3, stale_fundamentals, t3_tests
from trigger_engine.state import EngineState, T3Cut, T3State

D = dt.date(2029, 2, 28)          # month-end, not quarter-end
Q = dt.date(2029, 3, 31)          # quarter-end (quarterly rebalance)
FILED = dt.date(2029, 2, 15)      # fresh filing date for fixtures
EMPTY = T3State()


def fi(eps, eps0, roe, roe0, lev, lev0, filing=FILED, period_end=None, basis="annual"):
    return FundamentalsInput(eps, eps0, roe, roe0, lev, lev0, period_end, basis, filing)


# From backtest/t3_snapshot.csv (FY figures; ROE as fraction)
NWSA = fi(1.03, 2.07, 0.06720619282195636, 0.06720619282195636 + 0.067282067948501805,
          1.791641057160418, 1.791641057160418 + 0.2860974587406422)
ADSK = fi(5.23, 5.12, 0.3691297208538588, 0.3691297208538588 + 0.05513582664709505,
          1.3745600804424334, 1.3745600804424334 + 0.2774734896027571)
FIG = fi(-3.71, -1.501905, -0.8277698010314827, -0.8277698010314827 + 0.27483121020468037,
         -0.04586767362453848, -0.04586767362453848 + 0.012788898539513267)


def f(eps_chg=0.0, roe_pts=0.0, lev_chg=0.0, **kw):
    return fi(1.0 + eps_chg, 1.0, 0.20 + roe_pts, 0.20, 1.0 + lev_chg, 1.0, **kw)


ALL3 = f(-0.5, -0.1, 1.0)


# ---- firing / non-firing / exact thresholds -------------------------------------
def test_snapshot_fires_pending_review_halve(cfg):
    o = evaluate_t3({"NWSA": NWSA, "ADSK": ADSK}, {}, EMPTY, cfg, D)
    assert o.result.status == "pending_review" and not o.result.active
    cut = o.state.cuts["NWSA"]
    assert set(o.state.cuts) == {"NWSA"} and cut.failed_tests == ("eps", "roe")
    assert (cut.review, cut.action) == ("pending", "halve") and cut.review_log[0]["event"] == "fired"
    assert o.result.values["names"]["ADSK"]["failed"] == 1
    assert "proposed halve" in o.result.reason


def test_not_fired_one_of_three(cfg):
    o = evaluate_t3({"ADSK": ADSK}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired" and o.state == EMPTY


def test_exact_thresholds_do_not_fail(cfg):
    # "more than" in all three tests -> exact values do not fail
    assert t3_tests(f(-0.10, -0.03, 0.5), cfg) == {"eps": False, "roe": False, "debt_ebitda": False}
    assert t3_tests(f(-0.1001, -0.0301, 0.5001), cfg) == {"eps": True, "roe": True, "debt_ebitda": True}
    assert evaluate_t3({"MSFT": f(-0.10, -0.03, 0.5)}, {}, EMPTY, cfg, D).result.status == "not_fired"
    o = evaluate_t3({"MSFT": f(-0.11, -0.031, 0.5)}, {}, EMPTY, cfg, D)
    assert o.state.cuts["MSFT"].failed_tests == ("eps", "roe")


# ---- evaluability -------------------------------------------------------------------
def test_negative_prior_eps_not_evaluable(cfg):
    assert t3_tests(FIG, cfg) == {"eps": None, "roe": True, "debt_ebitda": False}
    o = evaluate_t3({"FIG": FIG}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired" and o.state == EMPTY
    assert o.result.values["names"]["FIG"]["evaluable"] == 2
    assert any("FIG eps: prior EPS is zero or negative" in x for x in o.result.values["not_evaluable"])


def test_missing_debt_line_not_evaluable(cfg):
    anet = fi(2.75, 2.23, 0.2838, 0.2853, None, None)
    o = evaluate_t3({"ANET": anet}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired"
    assert o.result.values["not_evaluable"] == ["ANET debt_ebitda: debt or EBITDA line missing (or EBITDA <= 0)"]


def test_two_fails_among_two_evaluable_fires(cfg):
    o = evaluate_t3({"SHOP": fi(0.8, 1.0, 0.10, 0.20, None, None)}, {}, EMPTY, cfg, D)
    assert o.state.cuts["SHOP"].failed_tests == ("eps", "roe")


def test_one_evaluable_test_never_fires(cfg):
    o = evaluate_t3({"SHOP": fi(0.5, 1.0, None, None, None, None)}, {}, EMPTY, cfg, D)
    assert o.result.status == "not_fired" and len(o.result.values["not_evaluable"]) == 2


def test_quarterly_yoy_is_early_warning_only(cfg):
    q = f(-0.5, -0.1, 1.0, basis="quarterly_yoy")
    o = evaluate_t3(None, {}, EMPTY, cfg, D, quarterly={"SHOP": q})
    assert o.state == EMPTY and not o.result.active and o.result.status == "not_scheduled"
    assert o.result.values["early_warning_names"] == ["SHOP"]
    o = evaluate_t3({"SHOP": q}, {}, EMPTY, cfg, D)
    assert o.state == EMPTY and o.result.values["early_warning_names"] == ["SHOP"]


# ---- human gate ---------------------------------------------------------------------
def test_confirm_and_reject_logged(cfg):
    s = evaluate_t3({"NWSA": NWSA}, {}, EMPTY, cfg, D).state
    ok = evaluate_t3(None, {"NWSA": {"decision": "confirm", "reviewer": "Claire", "note": "no one-time item"}},
                     s, cfg, Q)
    cut = ok.state.cuts["NWSA"]
    assert ok.result.status == "fired" and ok.result.active and ok.result.state_changed
    assert (cut.review, cut.action) == ("confirmed", "halve")
    assert cut.review_log[-1]["reviewer"] == "Claire" and cut.review_log[-1]["decision"] == "confirm"
    no = evaluate_t3(None, {"NWSA": False}, s, cfg, Q)
    assert not no.result.active and no.state.cuts["NWSA"].review == "rejected"
    assert no.state.cuts["NWSA"].review_log[-1]["decision"] == "reject"


def test_all_three_fail_is_pending_halve_reviewer_may_exit(cfg):
    o = evaluate_t3({"SHOP": ALL3}, {}, EMPTY, cfg, D)
    cut = o.state.cuts["SHOP"]
    assert (cut.review, cut.action, cut.failed_tests) == ("pending", "halve", ("eps", "roe", "debt_ebitda"))
    assert cut.cut_fraction is None and o.result.values["cuts"]["SHOP"]["exit_allowed"]
    assert o.result.status == "pending_review" and "reviewer may choose exit" in o.result.reason
    ex = evaluate_t3(None, {"SHOP": {"decision": "confirm", "action": "exit", "reviewer": "Laura"}}, o.state, cfg, Q)
    cut = ex.state.cuts["SHOP"]
    assert (cut.review, cut.action) == ("confirmed", "exit")
    assert cut.review_log[-1] == {"date": "2029-03-31", "event": "review", "decision": "confirm",
                                  "action": "exit", "reviewer": "Laura", "note": None}
    assert ex.result.values["cuts"]["SHOP"]["action"] == "exit"


def test_exit_refused_when_not_all_three(cfg):
    s = evaluate_t3({"NWSA": NWSA}, {}, EMPTY, cfg, D).state
    o = evaluate_t3(None, {"NWSA": {"decision": "confirm", "action": "exit"}}, s, cfg, Q)
    cut = o.state.cuts["NWSA"]
    assert cut.action == "halve" and cut.review_log[-1]["requested_action"] == "exit"
    assert any("exit for NWSA not allowed" in n for n in o.result.values["notes"])


def test_bad_review_value_raises(cfg):
    s = evaluate_t3({"NWSA": NWSA}, {}, EMPTY, cfg, D).state
    with pytest.raises(ValueError):
        evaluate_t3(None, {"NWSA": {"decision": "maybe"}}, s, cfg, Q)


# ---- no automatic restore; manual clear at a quarterly rebalance ------------------
CONFIRMED = T3State({"NWSA": T3Cut("2029-02-28", ("eps", "roe"), "confirmed", "halve")})


def test_no_automatic_restore(cfg):
    o = evaluate_t3({"NWSA": f(0.05, 0.0, 0.0, filing=dt.date(2029, 8, 1))}, {}, CONFIRMED, cfg, dt.date(2029, 8, 31))
    assert "NWSA" in o.state.cuts and o.result.active and o.result.status == "active"
    assert o.result.values["held_below_threshold"] == ["NWSA"] and "until a person clears it" in o.result.reason


def test_cut_holds_between_updates(cfg):
    o = evaluate_t3(None, {}, CONFIRMED, cfg, Q)
    assert o.result.status == "active" and o.state == CONFIRMED


def test_failed_tests_change_keeps_review_and_flags_rereview(cfg):
    o = evaluate_t3({"NWSA": ALL3}, {}, CONFIRMED, cfg, D)
    cut = o.state.cuts["NWSA"]
    assert cut.review == "confirmed" and cut.rereview and o.result.active
    assert cut.review_log[-1]["event"] == "failed_tests_changed"


def test_manual_clear_at_quarter_end(cfg):
    o = evaluate_t3(None, {"NWSA": {"decision": "clear", "reviewer": "Claire", "note": "recovered"}},
                    CONFIRMED, cfg, Q)
    assert "NWSA" not in o.state.cuts and o.result.status == "released" and o.result.state_changed
    c = o.state.cleared["NWSA"]
    assert c["cleared_on"] == "2029-03-31" and c["reviewer"] == "Claire" and c["review_log"][-1]["event"] == "cleared"
    # round-trips through JSON
    es = EngineState(t3=o.state)
    assert EngineState.from_json(es.to_json()).t3 == o.state


def test_manual_clear_ignored_off_quarter(cfg):
    o = evaluate_t3(None, {"NWSA": {"decision": "clear"}}, CONFIRMED, cfg, D)
    assert "NWSA" in o.state.cuts and o.result.active
    assert o.state.cuts["NWSA"].review_log[-1]["event"] == "clear_ignored_not_quarter_end"


def test_refire_after_clear_starts_new_review(cfg):
    o = evaluate_t3(None, {"NWSA": {"decision": "clear"}}, CONFIRMED, cfg, Q)
    o2 = evaluate_t3({"NWSA": NWSA}, {}, o.state, cfg, dt.date(2029, 4, 30))
    assert o2.state.cuts["NWSA"].review == "pending" and "NWSA" in o2.state.cleared


# ---- staleness: annual 455 days, quarterly 120 days after the SEC filing --------
@pytest.mark.parametrize("days,stale", [(454, False), (455, False), (456, True)])
def test_annual_staleness_limit(cfg, days, stale):
    x = f(-0.5, -0.1, 0.0, filing=D - dt.timedelta(days=days))
    assert (stale_fundamentals(x, D, cfg) is not None) == stale
    o = evaluate_t3({"SHOP": x}, {}, EMPTY, cfg, D)
    assert ("SHOP" in o.state.cuts) == (not stale)
    if stale:
        info = o.result.values["names"]["SHOP"]
        assert info["outcome"] == "not_evaluable_stale" and info["evaluable"] == 0
        assert o.result.status == "skipped" and "456 days" in o.result.values["stale"][0]
        assert "limit 455 for annual rows" in o.result.values["stale"][0]
        assert o.result.values["not_evaluable"][0].startswith("SHOP all tests: stale annual row")


@pytest.mark.parametrize("days,stale", [(119, False), (120, False), (121, True)])
def test_quarterly_staleness_limit(cfg, days, stale):
    q = f(-0.5, -0.1, 1.0, basis="quarterly_yoy_early_warning", filing=D - dt.timedelta(days=days))
    assert (stale_fundamentals(q, D, cfg) is not None) == stale
    o = evaluate_t3(None, {}, EMPTY, cfg, D, quarterly={"SHOP": q})
    assert o.state == EMPTY                                   # never fires either way
    assert o.result.values["early_warning_names"] == ([] if stale else ["SHOP"])
    if stale:
        assert "limit 120 for quarterly_yoy_early_warning rows" in o.result.values["early_warning_stale"][0]


def test_missing_filing_date_falls_back_to_period_end_and_logs(cfg):
    x = f(-0.5, -0.1, 0.0, filing=None, period_end=dt.date(2028, 6, 30))       # 243 days: fresh for annual
    assert stale_fundamentals(x, D, cfg) is None
    o = evaluate_t3({"SHOP": x}, {}, EMPTY, cfg, D)
    assert "SHOP" in o.state.cuts
    assert o.result.values["filing_date_fallback"] == [
        "SHOP: filing_date missing (annual); staleness measured from period end 2028-06-30"]
    assert "filing date fallback" in o.result.reason
    old = f(filing=None, period_end=D - dt.timedelta(days=456))
    assert "period end (filing date missing)" in stale_fundamentals(old, D, cfg)
    assert stale_fundamentals(f(filing=None, period_end=None), D, cfg) is not None
    c = replace(cfg, staleness=replace(cfg.staleness, fundamentals_missing_filing_date="skip"))
    assert stale_fundamentals(x, D, c) is not None


def test_filing_date_preferred_over_period_end(cfg):
    x = f(filing=D - dt.timedelta(days=10), period_end=D - dt.timedelta(days=600))
    assert stale_fundamentals(x, D, cfg) is None


def test_stale_name_keeps_existing_cut(cfg):
    x = f(0.1, 0.0, 0.0, filing=dt.date(2027, 6, 30))
    o = evaluate_t3({"NWSA": x}, {}, CONFIRMED, cfg, D)
    assert o.state == CONFIRMED and o.result.active


def test_non_sleeve_name_ignored(cfg):
    o = evaluate_t3({"QUAL": ALL3}, {}, EMPTY, cfg, D)
    assert o.state == EMPTY and o.result.values["notes"]


def test_no_new_fundamentals(cfg):
    o = evaluate_t3(None, {}, EMPTY, cfg, D)
    assert o.result.status == "not_scheduled" and not o.result.active
