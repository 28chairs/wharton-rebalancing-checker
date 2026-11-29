import json
import math
import random
from datetime import date

import pytest

from optimize import (DEFAULTS, MVInputs, T3Name, TriggerStates, build_targets, check_weights,
                      glide_step, glide_weights, glide_weights_at, is_transfer_date, mv_tilt, path_value,
                      plan_transfer, project_reserve, reserve_required, sleeves_of)
from optimize.config import SLEEVE_NAMES, BASE_TARGETS

A = pytest.approx
PRE = date(2029, 6, 30)          # before the glide


def S(**kw):
    kw.setdefault("run_date", PRE)
    return TriggerStates(**kw)


def sl(res):
    return {k: round(v, 10) for k, v in res.sleeves.items()}


# ------------------------------------------------------------------ base
def test_base_targets_match_prd_section2():
    r = build_targets(S())
    assert sl(r) == {"SPMO": 0.35, "QUAL": 0.40, "GROWTH": 0.20, "SGOV": 0.05}
    assert r.weights["MSFT"] == A(0.03) and r.weights["DUOL"] == A(0.01)
    assert r.checks["ok"]
    assert sum(BASE_TARGETS[n] for n in ("MSFT", "AVGO", "TSM", "ANET")) == A(0.10)
    assert sum(BASE_TARGETS[n] for n in ("ADBE", "NWSA", "ADSK", "SHOP", "FIG", "SCHL", "DUOL")) == A(0.10)


# ------------------------------------------------------------------ T6
QS = {"glide_mode": "quarterly_steps"}
NINE = {"glide_mode": "quarterly_steps_ends_q4_2032"}
BTM = {"equity_adjustment_mode": "backtest"}
BASE4 = [0.35, 0.40, 0.20, 0.05]; END4 = [0.10, 0.50, 0.05, 0.35]


def mix(a):
    return [(1 - a) * b + a * e for b, e in zip(BASE4, END4)]


def s4(res_or_w):
    s = res_or_w.sleeves if hasattr(res_or_w, "sleeves") else sleeves_of(res_or_w)
    return [s["SPMO"], s["QUAL"], s["GROWTH"], s["SGOV"]]


def test_default_glide_mode_is_research_monthly():
    from optimize import glide_mode
    assert DEFAULTS["glide_mode"] == "research_monthly" and glide_mode() == "research_monthly"


# research: engine.py evaluates glide(i) at the close of month i, i = months since 2028-01,
# quarter-end rebalances at i = 35, 38, ..., 59; a = (i - 33)/27 (results2.py / mc_t5.py)
RESEARCH_TABLE = [  # asof (quarter-end data date), run (next NYSE day), m, 27ths
    ("2030-06-30", "2030-07-01", 29, 0), ("2030-09-30", "2030-10-01", 32, 0),
    ("2030-12-31", "2031-01-02", 35, 2), ("2031-03-31", "2031-04-01", 38, 5),
    ("2031-06-30", "2031-07-01", 41, 8), ("2031-09-30", "2031-10-01", 44, 11),
    ("2031-12-31", "2032-01-02", 47, 14), ("2032-03-31", "2032-04-01", 50, 17),
    ("2032-06-30", "2032-07-01", 53, 20), ("2032-09-30", "2032-10-01", 56, 23),
    ("2032-12-31", "2033-01-03", 59, 26)]


@pytest.mark.parametrize("asof,run,m,k", RESEARCH_TABLE)
def test_research_monthly_fraction_table(asof, run, m, k):
    from optimize import glide_fraction
    g = glide_fraction(date.fromisoformat(asof), date.fromisoformat(run))
    assert g["m"] == m and g["fraction"] == A(k / 27) and g["evaluated_month"] == asof[:7]
    r = build_targets(TriggerStates(asof_date=date.fromisoformat(asof), run_date=date.fromisoformat(run)))
    assert s4(r) == A(mix(k / 27)) and r.glide["fraction"] == A(k / 27)
    assert sum(r.weights.values()) == A(1.0) and r.checks["ok"]


def test_research_fraction_matches_backtest_formula_every_month():
    from optimize import research_fraction
    for m in range(0, 72):
        assert research_fraction(m) == A(min(1, max(0, (m - 33) / 27)))
    assert research_fraction(60) == 1.0 and research_fraction(59) == A(26 / 27)


def test_research_monthly_jan_2033_trade_is_26_27_not_end_mix_and_is_reported():
    # Research never evaluates m = 60: its last quarter-end rebalance is the Dec 2032 close (m = 59).
    r = build_targets(TriggerStates(asof_date=date(2032, 12, 31), run_date=date(2033, 1, 3)))
    assert r.glide["fraction"] == A(26 / 27) and r.glide["quarter"] == 10
    assert s4(r) == A(mix(26 / 27))
    assert any("not fully reached" in n for n in r.notes)        # reported, not forced
    # later trades reach the end mix exactly
    r2 = build_targets(TriggerStates(asof_date=date(2033, 3, 31), run_date=date(2033, 4, 1)))
    assert r2.glide["fraction"] == 1.0 and sl(r2) == {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35}


def test_research_monthly_trade_month_switch_lands_jan_2033_on_end_mix():
    cfg = {"t6_research_eval": "trade_month"}
    r = build_targets(TriggerStates(asof_date=date(2032, 12, 31), run_date=date(2033, 1, 3)), cfg)
    assert r.glide["fraction"] == 1.0 and r.glide["m"] == 60
    assert sl(r) == {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35} and not r.notes
    r = build_targets(TriggerStates(asof_date=date(2030, 12, 31), run_date=date(2031, 1, 2)), cfg)
    assert r.glide["fraction"] == A(3 / 27)
    with pytest.raises(ValueError):
        build_targets(S(), {"t6_research_eval": "x"})


def test_research_monthly_off_cycle_keeps_latest_quarter_end_value():
    from optimize import glide_fraction
    for asof, run in [("2031-01-31", "2031-02-03"), ("2031-02-28", "2031-03-03")]:
        g = glide_fraction(date.fromisoformat(asof), date.fromisoformat(run))
        assert g["m"] == 35 and g["evaluated_month"] == "2030-12" and g["fraction"] == A(2 / 27)
    # run_date only: data month = the month before the trade month
    g = glide_fraction(None, date(2031, 1, 2))
    assert g["m"] == 35 and g["fraction"] == A(2 / 27)
    assert glide_fraction(None, date(2028, 1, 3))["fraction"] == 0.0


def test_research_monthly_follows_t6_start_end_overrides():
    from optimize import research_fraction
    cfg = {"t6_start": (2030, 1)}          # Jan 2030 = m 24 -> a = (m - 24)/36 (results2.py "month 24")
    assert research_fraction(42, cfg) == A(18 / 36) and research_fraction(60, cfg) == 1.0


def test_glide_label_is_calendar_quarter_in_every_mode():
    for cfg in (None, QS):
        assert [glide_step(d, cfg) for d in (date(2030, 9, 30), date(2030, 10, 1), date(2031, 1, 2), date(2033, 1, 3))] \
            == [0, 1, 2, 10]


@pytest.mark.parametrize("d,step", [
    (date(2028, 1, 2), 0), (date(2030, 9, 30), 0), (date(2030, 10, 1), 1), (date(2030, 12, 31), 1),
    (date(2031, 1, 2), 2), (date(2031, 4, 1), 3), (date(2032, 7, 1), 8), (date(2032, 10, 1), 9),
    (date(2033, 1, 2), 10), (date(2033, 3, 31), 10), (date(2035, 1, 1), 10)])
def test_glide_step_calendar_quarterly_steps(d, step):
    # quarterly_steps switch (was ten_step): Q4 2030 first move, January 2033 the 10th step
    assert glide_step(d, QS) == step


def test_quarterly_steps_ten_steps_of_one_tenth():
    from optimize import glide_total_steps
    assert glide_total_steps(QS) == 10
    g = [sleeves_of(glide_weights(glide_step(d, QS), QS)) for d in (date(2030, 9, 30), date(2030, 10, 1))]
    assert g[0]["SGOV"] == A(0.05) and g[1]["SGOV"] == A(0.05 + 0.30 / 10)
    r = build_targets(TriggerStates(run_date=date(2033, 1, 2)), QS)
    assert sl(r) == {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35}
    assert r.weights["MSFT"] == A(0.03 * 0.25)  # growth names keep PRD proportions
    assert r.steps[0].trigger == "T6" and "quarter 10 of 10" in r.steps[0].description


@pytest.mark.parametrize("d,step", [
    (date(2030, 9, 30), 0), (date(2030, 10, 1), 1), (date(2031, 1, 2), 2),
    (date(2032, 10, 1), 9), (date(2033, 1, 2), 9)])
def test_glide_step_calendar_nine_step_switch(d, step):
    assert glide_step(d, NINE) == step


def test_old_glide_names_raise_with_hint():
    for old, hint in [("ten_step", "quarterly_steps"), ("nine_step_ends_q4_2032", "quarterly_steps_ends_q4_2032"),
                      ("backtest", "research_monthly"), ("prd_sample", "quarterly_steps_ends_q4_2032")]:
        with pytest.raises(ValueError, match="renamed 'glide_mode'.*" + hint):
            build_targets(S(), {"t6_convention": old})
        with pytest.raises(ValueError, match=hint):
            build_targets(S(), {"glide_mode": old})
    with pytest.raises(ValueError):
        glide_step(date(2031, 1, 1), {"glide_mode": "x"})


@pytest.mark.parametrize("cfg,n", [(QS, 10), (NINE, 9)])
def test_glide_linear_and_end_mix(cfg, n):
    for k in range(n + 1):
        assert s4(glide_weights(k, cfg)) == A(mix(k / n))
        assert sum(glide_weights(k, cfg).values()) == A(1.0)


def test_glide_weights_at_fraction():
    from optimize import glide_weights_at
    for a in (0, 0.25, 26 / 27, 1):
        assert s4(glide_weights_at(a)) == A(mix(a))
    with pytest.raises(ValueError):
        glide_weights_at(1.2)


def test_explicit_t6_step_and_fraction_overrides():
    assert sl(build_targets(S(t6_step=10), QS))["SGOV"] == A(0.35)
    assert sl(build_targets(S(t6_step=9), NINE))["SGOV"] == A(0.35)
    with pytest.raises(ValueError):
        build_targets(S(t6_step=11), QS)
    with pytest.raises(ValueError):
        build_targets(S(t6_step=10), NINE)
    with pytest.raises(ValueError, match="t6_fraction"):
        build_targets(S(t6_step=2))                    # research_monthly takes a fraction, not a step
    assert sl(build_targets(S(t6_fraction=1.0)))["SGOV"] == A(0.35)
    assert s4(build_targets(S(t6_fraction=0.5), QS)) == A(mix(0.5))
    for bad in (dict(t6_fraction=1.5), dict(t6_fraction=0.5, t6_step=1)):
        with pytest.raises(ValueError):
            build_targets(S(**bad), QS)


# ------------------------------------------------------------------ T1
def test_t1_tier1_sets_sgov_35_prorata():
    r = build_targets(S(t1_tier=1))
    s = r.sleeves
    assert s["SGOV"] == A(0.35)
    k = 0.65 / 0.95
    assert s["SPMO"] == A(0.35 * k) and s["QUAL"] == A(0.40 * k) and s["GROWTH"] == A(0.20 * k)
    assert r.weights["MSFT"] == A(0.03 * k)
    assert r.checks["ok"]


def test_t1_tier2_sets_sgov_50():
    r = build_targets(S(t1_tier=2))
    assert r.sleeves["SGOV"] == A(0.50)
    assert r.sleeves["SPMO"] / r.sleeves["QUAL"] == A(0.35 / 0.40)
    assert r.checks["ok"]


def test_t1_redeploy_tier0_is_target():
    assert sl(build_targets(S(t1_tier=0))) == sl(build_targets(S()))


def test_t1_invalid_tier():
    with pytest.raises(ValueError):
        build_targets(S(t1_tier=3))


# ------------------------------------------------------------------ T1 vs T6 (max, never added)
def test_t1_vs_glide_glide_higher_wins():
    # Jan 2033 glide SGOV 35%; tier 1 also 35% -> stays 35%, not 70%
    r = build_targets(TriggerStates(run_date=date(2033, 1, 2), t1_tier=1), QS)
    assert sl(r) == {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35}
    assert any("glide level kept" in n for n in r.notes)


def test_t1_vs_glide_t1_higher_wins():
    d = date(2032, 1, 2)
    r = build_targets(TriggerStates(run_date=d, t1_tier=2))
    g = sleeves_of(glide_weights_at(r.glide["fraction"]))
    assert r.glide["fraction"] == A(14 / 27)
    assert g["SGOV"] < 0.50
    assert r.sleeves["SGOV"] == A(0.50)
    k = 0.50 / (1 - g["SGOV"])
    assert r.sleeves["QUAL"] == A(g["QUAL"] * k)


def test_t1_vs_glide_mid_glide_tier1():
    r = build_targets(TriggerStates(asof_date=date(2031, 3, 31), run_date=date(2031, 4, 1), t1_tier=1))
    assert r.glide["fraction"] == A(5 / 27) and sleeves_of(glide_weights_at(5 / 27))["SGOV"] == A(0.05 + 0.30 * 5 / 27)
    assert r.sleeves["SGOV"] == A(0.35)


# ------------------------------------------------------------------ T2
def test_t2_fixed_shift_10_points():
    r = build_targets(S(t2_active=True))
    assert sl(r) == {"SPMO": 0.25, "QUAL": 0.50, "GROWTH": 0.20, "SGOV": 0.05}
    assert r.mv_tilt["status"] == "skipped"  # no returns supplied -> logged, not guessed


def test_t2_inactive_no_shift():
    assert build_targets(S(t2_active=False)).sleeves["SPMO"] == A(0.35)


def test_t2_shift_limited_by_spmo_weight_end_of_glide():
    r = build_targets(TriggerStates(run_date=date(2033, 1, 2), t2_active=True), QS)
    assert r.sleeves["SPMO"] == A(0.0) and r.sleeves["QUAL"] == A(0.60)
    assert r.checks["ok"]
    # research default: the Jan 2033 trade is at 26/27 -> SPMO 10.93% - 10 pts, no limit hit
    r = build_targets(TriggerStates(asof_date=date(2032, 12, 31), run_date=date(2033, 1, 3), t2_active=True))
    assert r.sleeves["SPMO"] == A(mix(26 / 27)[0] - 0.10) and r.sleeves["QUAL"] == A(mix(26 / 27)[1] + 0.10)


def _rets(seed, n, mu, sd):
    rnd = random.Random(seed)
    return [rnd.gauss(mu, sd) for _ in range(n)]


def test_mv_tilt_closed_form_matches_brainstorm_example():
    # BRN worked example: sM=18%, sQ=15%, rho=.9, lambda=4, muM-muQ=1%, c=.75 -> w_M* ~ 18.3%
    # Build monthly series with exactly those annualized moments via a 2-point construction.
    sM, sQ, rho = 0.18 / math.sqrt(12), 0.15 / math.sqrt(12), 0.9
    n = 240
    rnd = random.Random(1)
    z1 = [rnd.gauss(0, 1) for _ in range(n)]; z2 = [rnd.gauss(0, 1) for _ in range(n)]
    # orthonormalize to get exact sample moments
    def std(v):
        m = sum(v) / len(v); v = [x - m for x in v]; s = math.sqrt(sum(x * x for x in v) / (len(v) - 1)); return [x / s for x in v]
    z1 = std(z1)
    proj = sum(a * b for a, b in zip(z1, z2)) / sum(a * a for a in z1)
    z2 = std([b - proj * a for a, b in zip(z1, z2)])
    m = [0.01 / 12 + sM * a for a in z1]
    q = [sQ * (rho * a + math.sqrt(1 - rho ** 2) * b) for a, b in zip(z1, z2)]
    out = mv_tilt(m, q, 0.35, 0.40)
    assert out["status"] == "ok"
    assert out["w_spmo_star"] == A(0.1825, abs=2e-3)
    assert out["tilt_raw"] == A(0.35 - out["w_spmo_star"])
    assert out["tilt_capped"] == A(0.10)     # 16.7 pts raw -> capped at 10
    assert out["applied"] is False


def test_mv_tilt_logged_but_never_applied():
    m, q = _rets(2, 36, 0.0, 0.05), _rets(3, 36, 0.01, 0.03)
    r = build_targets(S(t2_active=True, t2_mv=MVInputs(spmo=m, qual=q)))
    assert r.mv_tilt["status"] == "ok"
    assert 0.0 <= r.mv_tilt["tilt_capped"] <= 0.10
    assert r.sleeves["SPMO"] == A(0.25)      # fixed shift only


def test_mv_tilt_negative_suggestion_clipped_to_zero():
    m, q = _rets(4, 60, 0.03, 0.04), _rets(5, 60, -0.01, 0.04)  # SPMO far better -> wants more SPMO
    out = mv_tilt(m, q, 0.35, 0.40)
    assert out["tilt_raw"] < 0 and out["tilt_capped"] == 0.0


def test_mv_tilt_data_quality_skips():
    assert mv_tilt([0.01] * 5, [0.01] * 5, 0.35, 0.40)["status"] == "skipped"
    assert mv_tilt([0.01] * 12, [0.01] * 13, 0.35, 0.40)["status"] == "skipped"
    assert mv_tilt([0.01] * 24, [0.01] * 24, 0.35, 0.40)["status"] == "skipped"  # degenerate


# ------------------------------------------------------------------ T4
def test_t4_trims_sleeve_20_to_10_prorata_to_qual():
    r = build_targets(S(t4_active=True))
    assert sl(r) == {"SPMO": 0.35, "QUAL": 0.50, "GROWTH": 0.10, "SGOV": 0.05}
    ai = sum(r.weights[n] for n in ("MSFT", "AVGO", "TSM", "ANET"))
    assert ai == A(0.05)                      # both slices cut pro-rata
    for n in SLEEVE_NAMES:
        assert r.weights[n] == A(BASE_TARGETS[n] / 2)


def test_t4_restored_when_inactive():
    assert build_targets(S(t4_active=False)).sleeves["GROWTH"] == A(0.20)


# ------------------------------------------------------------------ T2 + T4 both into QUAL
def test_t2_plus_t4_qual_reaches_60():
    r = build_targets(S(t2_active=True, t4_active=True))
    assert sl(r) == {"SPMO": 0.25, "QUAL": 0.60, "GROWTH": 0.10, "SGOV": 0.05}  # OPT rule 2: 40+10+10
    assert [s.trigger for s in r.steps] == ["BASE", "T4", "T2"]
    assert r.checks["ok"]


def test_t2_t4_then_t1_scales_equities_backtest_mode_is_default():
    assert DEFAULTS["equity_adjustment_mode"] == "backtest"
    r = build_targets(S(t2_active=True, t4_active=True, t1_tier=1))
    assert r.weights == A(build_targets(S(t2_active=True, t4_active=True, t1_tier=1), BTM).weights)
    k = 0.65 / 0.95
    assert r.sleeves["QUAL"] == A(0.60 * k) and r.sleeves["SPMO"] == A(0.25 * k)
    assert r.sleeves["SGOV"] == A(0.35)
    assert [s.trigger for s in r.steps] == ["BASE", "T4", "T2", "T1"]


def test_t1_first_prd_literal_mode_switch():
    r = build_targets(S(t2_active=True, t4_active=True, t1_tier=1), {"equity_adjustment_mode": "prd_literal"})
    assert [s.trigger for s in r.steps] == ["BASE", "T1", "T4", "T2"]
    k = 0.65 / 0.95
    assert r.sleeves["SGOV"] == A(0.35)
    assert r.sleeves["SPMO"] == A(0.35 * k - 0.10)
    assert r.sleeves["GROWTH"] == A(0.20 * k * 0.5)
    assert sum(r.weights.values()) == A(1.0)


# ------------------------------------------------------------------ T3
def test_t3_confirmed_halves_name_into_qual():
    r = build_targets(S(t3={"NWSA": T3Name(fails=2, confirmed=True)}))
    assert r.weights["NWSA"] == A(0.0075) and r.weights["QUAL"] == A(0.4075)
    assert r.checks["ok"]


def test_t3_unconfirmed_no_cut():
    r = build_targets(S(t3={"SHOP": T3Name(fails=2, confirmed=False), "ADSK": T3Name(fails=1, confirmed=True)}))
    assert r.weights["SHOP"] == A(0.015) and r.weights["ADSK"] == A(0.015)
    assert any("NOT human-confirmed" in n for n in r.notes)


def test_t3_and_t4_same_name_larger_cut_once():
    r = build_targets(S(t4_active=True, t3={"NWSA": T3Name(fails=2, confirmed=True)}))
    assert r.weights["NWSA"] == A(0.0075)  # 50%, not 75%
    assert r.sleeves["QUAL"] == A(0.50)


def test_t3_bigger_cut_than_t4_applies_excess_only():
    r = build_targets(S(t4_active=True, t3={"NWSA": T3Name(fails=3, confirmed=True)}),
                      {"t3_cut_fraction_all_three": 0.75})
    assert r.weights["NWSA"] == A(0.015 * 0.25)
    assert r.sleeves["QUAL"] == A(0.50 + 0.015 * 0.25)
    r2 = build_targets(S(t4_active=True, t3={"NWSA": T3Name(fails=3, confirmed=True, cut_fraction=0.75)}))
    assert r2.weights == A(r.weights)


def test_t3_all_three_fail_halves_by_default_prd_wins():
    r = build_targets(S(t3={"SHOP": T3Name(fails=3, confirmed=True)}))
    assert r.weights["SHOP"] == A(0.0075)


def test_t3_rejects_non_sleeve_name():
    with pytest.raises(ValueError):
        build_targets(S(t3={"QUAL": T3Name(fails=2, confirmed=True)}))


# ------------------------------------------------------------------ all triggers together
def test_everything_on_in_jan_2033_passes_checks():
    r = build_targets(TriggerStates(run_date=date(2033, 1, 2), t1_tier=2, t2_active=True, t4_active=True,
                                    t3={"NWSA": T3Name(2, True), "SHOP": T3Name(2, True)}))
    assert r.sleeves["QUAL"] + r.sleeves["SPMO"] + r.sleeves["GROWTH"] == A(0.50)
    assert r.sleeves["SGOV"] == A(0.50)
    assert r.checks["ok"], r.checks
    assert all(v >= 0 for v in r.weights.values())


def test_randomized_states_always_valid():
    rnd = random.Random(7)
    for _ in range(500):
        st = TriggerStates(run_date=date(rnd.randint(2028, 2034), rnd.randint(1, 12), 1),
                           t1_tier=rnd.choice([0, 1, 2]), t2_active=rnd.random() < .5, t4_active=rnd.random() < .5,
                           t3={n: T3Name(rnd.randint(0, 3), rnd.random() < .5) for n in rnd.sample(SLEEVE_NAMES, 3)})
        r = build_targets(st, {"equity_adjustment_mode": rnd.choice(["prd_literal", "backtest"]),
                               "glide_mode": rnd.choice(["research_monthly", "quarterly_steps", "quarterly_steps_ends_q4_2032"]),
                               "t6_research_eval": rnd.choice(["data_month", "trade_month"])})
        assert r.checks["ok"], (st, r.checks)


# ------------------------------------------------------------------ weight checks
def test_check_ok_on_base():
    assert check_weights(dict(BASE_TARGETS)) == {"ok": True, "violations": []}


def test_check_name_cap_breach():
    w = dict(BASE_TARGETS); w["MSFT"] = 0.035; w["QUAL"] -= 0.005
    c = check_weights(w)
    assert not c["ok"] and [v["rule"] for v in c["violations"]] == ["name_cap"]
    assert c["violations"][0]["name"] == "MSFT"


def test_check_exactly_at_cap_passes():
    assert check_weights(dict(BASE_TARGETS))["ok"]   # MSFT is exactly 3%


def test_check_cap_does_not_apply_to_etfs():
    assert check_weights(dict(BASE_TARGETS))["ok"] and BASE_TARGETS["QUAL"] > 0.03


def test_check_sum_and_negative_and_leverage():
    w = dict(BASE_TARGETS); w["SGOV"] = 0.06
    assert [v["rule"] for v in check_weights(w)["violations"]] == ["sum_to_100"]
    w = dict(BASE_TARGETS); w["SGOV"] = -0.05; w["QUAL"] = 0.50
    assert "no_negative" in [v["rule"] for v in check_weights(w)["violations"]]
    w = {"SPMO": 1.5, "SGOV": -0.5}
    rules = [v["rule"] for v in check_weights(w)["violations"]]
    assert "no_leverage" in rules and "no_negative" in rules


def test_build_targets_reports_cap_breach_from_bad_base():
    base = dict(BASE_TARGETS); base["MSFT"] = 0.04; base["QUAL"] = 0.39
    r = build_targets(S(), {"base_targets": base})
    assert not r.checks["ok"] and r.checks["violations"][0]["name"] == "MSFT"
    assert r.weights["MSFT"] == A(0.04)    # reported, never silently fixed


# ------------------------------------------------------------------ T5
def test_reserve_matches_prd():
    assert reserve_required() == A(458_112, abs=0.5)
    assert DEFAULTS["t5_reserve"] == 458_112


def test_path_values_match_brainstorm_table():
    for y, v in {2027: 300_000, 2028: 321_000, 2029: 343_470, 2030: 367_513, 2031: 393_239,
                 2032: 420_766, 2033: 450_219}.items():
        assert path_value(y) == A(v, abs=1)


def test_project_reserve_brainstorm_example_watch():
    p = project_reserve(340_000, 2030)          # BRN: FR 0.925, ~394k projected, ~64k short
    assert p["FR"] == A(0.925, abs=1e-3)
    assert p["projected_A_2033"] == A(393_592.5, abs=1)
    assert p["projected_shortfall"] == A(458_112 - 393_592.5, abs=1)
    assert p["watch"] is True and p["earmark"] == 0.0


def test_project_reserve_on_track_no_watch():
    p = project_reserve(path_value(2031), 2031)
    assert p["FR"] == A(1.0) and p["watch"] is False


def test_project_reserve_short_projection_but_fr_above_95_no_watch():
    # PRD §4 T5 needs BOTH FR < 0.95 AND projection < R. FR = 0.96 in 2032 still projects short.
    a = 0.96 * path_value(2032)
    p = project_reserve(a, 2032)
    assert p["projected_shortfall"] > 0 and p["watch"] is False
    p = project_reserve(0.9499 * path_value(2032), 2032)
    assert p["watch"] is True


def _b_end():
    tgt = build_targets(TriggerStates(run_date=date(2033, 1, 2)), QS).weights   # exact end mix
    return tgt, {k: 200_000 * v for k, v in tgt.items()}   # B = $200k at end mix (SGOV $70k)


def test_t5_transfer_sgov_first():
    tgt, h = _b_end()
    p = plan_transfer(date(2033, 1, 2), 400_000, h, tgt)
    assert p["transfer"] == A(58_112)
    assert p["sales"]["SGOV"] == A(58_112) and sum(v for k, v in p["sales"].items() if k != "SGOV") == A(0)
    assert p["A_after"] == A(458_112) and p["B_after"] == A(200_000 - 58_112) and p["fully_funded"]


def test_t5_transfer_beyond_sgov_takes_overweight_next():
    tgt, h = _b_end()
    h["QUAL"] += 20_000; h["SPMO"] -= 20_000           # QUAL overweight
    p = plan_transfer(date(2033, 1, 2), 300_000, h, tgt)  # need 158,112 > SGOV 70k
    assert p["sales"]["SGOV"] == A(70_000)
    assert p["funding_order"][0][0] == "SGOV" and p["funding_order"][1][0] == "QUAL"
    assert sum(p["sales"].values()) == A(158_112)
    assert all(h[k] - p["sales"][k] >= -1e-6 for k in h)


def test_t5_transfer_capped_at_b_value():
    tgt, h = _b_end()
    p = plan_transfer(date(2033, 1, 15), 100_000, h, tgt)  # shortfall 358k > B 200k
    assert p["transfer"] == A(200_000) and p["B_after"] == A(0)
    assert p["uncovered"] == A(158_112) and not p["fully_funded"]
    assert all(h[k] - p["sales"][k] == A(0, abs=1e-6) for k in h)


def test_t5_no_transfer_when_a_covers_reserve():
    tgt, h = _b_end()
    p = plan_transfer(date(2033, 1, 2), 500_000, h, tgt)
    assert p["transfer"] == 0 and all(v == 0 for v in p["sales"].values())


def test_t5_transfer_only_january_2033():
    tgt, h = _b_end()
    assert is_transfer_date(date(2033, 1, 31)) and not is_transfer_date(date(2033, 2, 1))
    for d in (date(2032, 1, 2), date(2032, 12, 31), date(2033, 2, 1)):
        with pytest.raises(ValueError):
            plan_transfer(d, 300_000, h, tgt)


# ------------------------------------------------------------------ schema
def test_from_dict_roundtrip_json():
    payload = {"asof_date": "2030-12-31", "run_date": "2031-01-02", "t1_tier": 0, "t2_active": True, "t4_active": False,
               "t3": {"NWSA": {"fails": 2, "confirmed": False}},
               "t2_mv": {"spmo": [0.01] * 12, "qual": [0.02] * 12}, "inputs": {"t4_z": 1.2}}
    st = TriggerStates.from_dict(payload)
    r = build_targets(st)
    d = r.to_dict()
    json.dumps(d)
    assert d["asof_date"] == "2030-12-31" and d["run_date"] == "2031-01-02" and d["checks"]["ok"]
    assert r.sleeves["SGOV"] == A(0.05 + 0.30 * 2 / 27) and d["glide"]["fraction"] == A(2 / 27)
    with pytest.raises(ValueError):
        TriggerStates.from_dict({"run_date": "2031-01-02", "bogus": 1})


# ------------------------------------------------------------------ T3 exit (reviewer choice, all 3 fail)
def test_t3_exit_all_three_fail_goes_to_zero_into_qual():
    r = build_targets(S(t3={"SHOP": T3Name(fails=3, confirmed=True, cut_fraction=1.0)}))
    assert r.weights["SHOP"] == 0.0 and r.weights["QUAL"] == A(0.40 + 0.015)   # PRD §4 T3: proceeds -> QUAL
    assert sum(r.weights.values()) == A(1.0) and r.checks["ok"]


def test_t3_exit_with_t4_takes_larger_cut_once():
    r = build_targets(S(t4_active=True, t3={"SHOP": T3Name(fails=3, confirmed=True, cut_fraction=1.0)}))
    assert r.weights["SHOP"] == 0.0
    assert r.sleeves["GROWTH"] == A(0.10 - 0.0075) and r.sleeves["QUAL"] == A(0.50 + 0.0075)


def test_t3_exit_with_fewer_than_three_fails_rejected():
    for n in (2,):
        with pytest.raises(ValueError):
            build_targets(S(t3={"SHOP": T3Name(fails=n, confirmed=True, cut_fraction=1.0)}))


def test_t3_exit_unconfirmed_is_not_applied():
    r = build_targets(S(t3={"SHOP": T3Name(fails=3, confirmed=False, cut_fraction=1.0)}))
    assert r.weights["SHOP"] == A(0.015)


# ------------------------------------------------------------------ mode vs shared toml
def test_shared_toml_mode_is_reported_not_applied():
    cfg = {"_shared_equity_adjustment_mode": "prd_literal"}
    r = build_targets(S(t2_active=True, t1_tier=1), cfg)
    k = 0.65 / 0.95
    assert r.sleeves["SPMO"] == A(0.25 * k)            # backtest order: T2 then T1 scales
    assert any("Phase 3 owns this choice" in n for n in r.notes)
