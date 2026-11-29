"""Regenerate the Phase 4 JSON fixtures:  python make_fixtures.py

Trigger results use the Phase 2 TriggerResult.to_dict() shape; targets use
the Phase 3 optimize.adapters.to_phase4_targets() shape.

These stand in for Phase 2 (trigger results) and Phase 3 (target weights)
output until those modules exist. Prices are real closes from
data/yf_close.csv on 2026-11-27; holdings and trigger values are hypothetical.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2]))  # checker/ (for Roy's optimize package)
from optimize.adapters import to_phase4_targets  # noqa: E402
from optimize.schema import MVInputs, TriggerStates  # noqa: E402
from optimize.targets import build_targets  # noqa: E402
from optimize.transfer import plan_transfer  # noqa: E402
PRICES = {  # yf_close.csv, 2026-11-27 close
    "SPMO": 124.00, "QUAL": 54.67, "SGOV": 100.71, "MSFT": 492.85, "AVGO": 312.34,
    "TSM": 353.34, "ANET": 174.73, "ADBE": 234.79, "NWSA": 26.30, "ADSK": 251.88,
    "SHOP": 141.78, "FIG": 17.73, "SCHL": 38.63, "DUOL": 155.34,
}
IPS = {"SPMO": 0.35, "QUAL": 0.40, "SGOV": 0.05, "MSFT": 0.03, "AVGO": 0.025, "TSM": 0.025,
       "ANET": 0.02, "ADBE": 0.025, "NWSA": 0.015, "ADSK": 0.015, "SHOP": 0.015, "FIG": 0.01,
       "SCHL": 0.01, "DUOL": 0.01}
SLEEVE = [k for k in IPS if k not in ("SPMO", "QUAL", "SGOV")]
FINAL = {"SPMO": 0.10, "QUAL": 0.50, "growth": 0.05, "SGOV": 0.35}

COND = {
    "T1": "S&P 500 month-end close >= 10% below 52-week high (>= 15% escalates); redeploy above 10-month MA",
    "T2": "SPMO trails S&P 500 3 consecutive months with total shortfall >= 1.5%",
    "T3": ">= 2 of 3 fail per sleeve name: EPS -10%, ROE -3 pts, Debt/EBITDA +0.5x (needs human one-time-item check)",
    "T4": "Tech rel. P/B z-score > 2 AND rel. multiple up > 25% in 12 months; restore when z < 0.5",
    "T5": "January: Section A < 95% of 7% path AND 5% projection < $458,112; transfer only Jan 2033",
    "T6": "From Q4 2030, linear glide to 10/50/5/35 by Jan 2033 (Phase 3 sets the fraction applied)",
}


def holdings(values, cash):
    return {"cash": cash, "positions": {k: {"shares": math.floor(v / PRICES[k]), "price": PRICES[k]}
                                        for k, v in values.items()}}


def drifted(total, core, sleeve_scale=1.0):
    """core = SPMO/QUAL/SGOV weights; sleeve keeps IPS proportions scaled by remaining weight."""
    rest = 1 - sum(core.values())
    vals = {k: total * w for k, w in core.items()}
    sleeve_total = sum(IPS[k] for k in SLEEVE)
    for i, k in enumerate(SLEEVE):
        tilt = 1 + (0.15 if i % 3 == 0 else -0.08 if i % 3 == 1 else 0.0) * sleeve_scale
        vals[k] = total * rest * IPS[k] / sleeve_total * tilt
    s = sum(vals.values())
    return {k: v * total * (1 - 0.004) / s for k, v in vals.items()}


def glide(q, of=10):
    """Quarterly-steps glide weights at step q/of. Used only to build fixture holdings; targets come from phase3()."""
    f = q / of
    w = {"SPMO": 0.35 + (FINAL["SPMO"] - 0.35) * f, "QUAL": 0.40 + (FINAL["QUAL"] - 0.40) * f,
         "SGOV": 0.05 + (FINAL["SGOV"] - 0.05) * f}
    g = 0.20 + (FINAL["growth"] - 0.20) * f
    for k in SLEEVE:
        w[k] = IPS[k] / 0.20 * g
    return w


def phase3(asof, run, holdings_usd=None, section_a=None, **states):
    """Targets straight from Roy's Phase 3 (default glide_mode research_monthly):
    build_targets -> to_phase4_targets, plus plan_transfer for a T5 run."""
    a, r = date.fromisoformat(asof), date.fromisoformat(run)
    res = build_targets(TriggerStates(asof_date=a, run_date=r, **states))
    plan = None
    if holdings_usd is not None:
        plan = plan_transfer(r, section_a, holdings_usd, dict(res.weights), asof_date=a)
    t = to_phase4_targets(res, plan)
    assert abs(sum(t["weights"].values()) - 1) < 1e-9, sum(t["weights"].values())
    return t


def rnd(w):
    w = {k: round(v, 8) for k, v in w.items()}
    w["QUAL"] = round(w["QUAL"] + 1 - sum(w.values()), 8)  # put rounding dust in QUAL
    return w


ACTIVE = {"fired", "active"}


def trig(tid, status, values=None, reason="", active=None):
    """Phase 2 TriggerResult.to_dict() shape (trigger_engine/rules.py). Fractions, not percents."""
    return {"trigger": tid, "status": status,
            "active": (status in ACTIVE) if active is None else active,
            "state_changed": status in ("fired", "released"),
            "reason": reason or f"{tid} {status.replace('_', ' ')}", "values": values or {}}


def write(name, d):
    (HERE / f"{name}.json").write_text(json.dumps(d, indent=2) + "\n")


# A) Quarter start 2031-01-02 (glide quarter 2 of 10; research fraction 2/27) + T2 momentum shift
#    (mirrors PRD Section 7 example). Phase 3: base 33.15/40.74/7.22/18.89 -> T2 23.15/50.74/7.22/18.89.
# Synthetic 36-month SPMO/QUAL returns so Phase 3 logs a T2 mean-variance tilt (log only; ~7 pp).
MV = MVInputs(spmo=[0.0083 + 0.04 * math.sin(i * 1.3) for i in range(36)],
              qual=[0.009 + 0.02 * math.sin(i * 0.7 + 2.0) for i in range(36)])
targets_a = phase3("2030-12-31", "2031-01-02", t2_active=True, t2_mv=MV)
total = 212_400.0
write("quarterly_t6_t2", {
    "asof_date": "2030-12-31", "run_date": "2031-01-02", "data_timestamp": "2030-12-31T16:00:00-05:00", "run_type": "quarterly",
    "rebalance_due": True, "rebalance_reasons": ["quarter-end rebalance", "T2 changed state"],
    "section_a_value": 418_900.0,
    "holdings": holdings(drifted(total, {"SPMO": 0.31, "QUAL": 0.41, "SGOV": 0.085}), 850.0),
    "triggers": [
        trig("T1", "not_fired", {"t1_sp500_dd": 0.041, "above_sma10": True, "stage_after": "normal"}),
        trig("T2", "fired", {"months_trailing": 3, "window_months": 3, "total_difference": -0.018,
                             "monthly_differences": [-0.004, -0.009, -0.005],
                             "start_month": "2031-01", "end_month": "2031-07"}),
        trig("T3", "not_fired", {}, reason="T3 not fired: no 2-of-3 fails"),
        trig("T4", "not_fired", {"t4_relpb_z": 1.2, "t4_relpb_d12": 0.058269, "rise_12m_pct": 0.06}),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "fired", {"step": 2, "steps": 10, "step_label": "2 of 10"}),
    ],
    "targets": targets_a,
})

# B) Quarter-end 2029-03-30, no trigger fired: plain quarterly rebalance back to IPS targets
write("quarterly_no_signal", {
    "asof_date": "2029-03-30", "run_date": "2029-04-02", "data_timestamp": "2029-03-30T16:00:00-04:00", "run_type": "quarterly",
    "section_a_value": 331_500.0,
    "holdings": holdings(drifted(163_250.0, {"SPMO": 0.372, "QUAL": 0.388, "SGOV": 0.043}), 410.0),
    "triggers": [
        trig("T1", "not_fired", {"t1_sp500_dd": 0.027, "above_sma10": True, "stage_after": "normal"}),
        trig("T2", "not_fired", {"months_trailing": 1, "window_months": 3, "total_difference": -0.004}),
        trig("T3", "not_fired", {"names": {"ADSK": {"failed": 1}}}),
        trig("T4", "not_fired", {"t4_relpb_z": 1.13, "t4_relpb_d12": -0.015114, "rise_12m_pct": -0.015}),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "not_scheduled", {},
             reason="T6 not started: glide path begins 2030-10-01 (Q4 2030)."),
    ],
    "targets": {"weights": rnd(IPS), "base": "ips", "base_weights": rnd(IPS), "adjustments": []},
})

# C) Month-end 2029-05-31, no trigger fired: no signal, no trade
write("monthly_no_signal", {
    "asof_date": "2029-05-31", "run_date": "2029-06-01", "data_timestamp": "2029-05-31T16:00:00-04:00", "run_type": "monthly",
    "rebalance_due": False, "rebalance_reasons": [],
    "holdings": holdings(drifted(166_000.0, {"SPMO": 0.36, "QUAL": 0.395, "SGOV": 0.048}), 300.0),
    "triggers": [
        trig("T1", "not_fired", {"t1_sp500_dd": 0.019, "above_sma10": True, "stage_after": "normal"}),
        trig("T2", "not_fired", {"months_trailing": 0, "window_months": 3, "total_difference": 0.006}),
        trig("T3", "skipped", reason="T3 skipped: no new quarterly fundamentals this month"),
        trig("T4", "not_fired", {"t4_relpb_z": 1.05, "t4_relpb_d12": -0.008032, "rise_12m_pct": -0.008}),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "not_scheduled", {}, reason="T6 not started: glide path begins 2030-10-01 (Q4 2030)."),
    ],
    "targets": {"weights": rnd(IPS), "base": "ips", "base_weights": rnd(IPS), "adjustments": []},
})

# D) Quarter-end 2029-06-29: T3 fires on NWSA and SHOP (halve -> QUAL); T4 skipped on stale data
t3 = dict(IPS)
t3["NWSA"] = 0.0075
t3["SHOP"] = 0.0075
t3["QUAL"] += 0.015
write("quarterly_t3", {
    "asof_date": "2029-06-29", "run_date": "2029-07-02", "data_timestamp": "2029-06-29T16:00:00-04:00", "run_type": "quarterly",
    "holdings": holdings(drifted(168_900.0, {"SPMO": 0.355, "QUAL": 0.395, "SGOV": 0.05}), 520.0),
    "triggers": [
        trig("T1", "not_fired", {"t1_sp500_dd": 0.033, "above_sma10": True, "stage_after": "normal"}),
        trig("T2", "not_fired", {"months_trailing": 2, "window_months": 3, "total_difference": -0.011}),
        trig("T3", "fired", {"names": {
            "NWSA": {"failed": 2, "eps_change": -0.502, "roe_change_points": -6.7, "debt_ebitda_change": -0.29},
            "SHOP": {"failed": 2, "eps_change": -0.395, "roe_change_points": -8.3, "debt_ebitda_change": -0.74}},
            "active_cuts": ["NWSA", "SHOP"], "pending_review": []}),
        trig("T4", "skipped", reason="T4 skipped: data date 2029-03-31 is more than 45 days before 2029-06-30"),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "not_scheduled", {}, reason="T6 not started: glide path begins 2030-10-01 (Q4 2030)."),
    ],
    "targets": {"weights": rnd(t3), "base": "ips", "base_weights": rnd(IPS), "adjustments": [
        {"trigger": "T3", "ticker": "NWSA", "delta": -0.0075, "note": "halve name"},
        {"trigger": "T3", "ticker": "SHOP", "delta": -0.0075, "note": "halve name"},
        {"trigger": "T3", "ticker": "QUAL", "delta": 0.015, "note": "proceeds from NWSA, SHOP"}]},
})

# E) Event run 2029-10-31: T1 tier 1 (S&P -11.4%): SGOV to 35%, equities cut pro rata
scale = 0.65 / 0.95
t1 = {k: (0.35 if k == "SGOV" else v * scale) for k, v in IPS.items()}
adj = [{"trigger": "T1", "ticker": k, "delta": round(t1[k] - IPS[k], 8),
        "note": "fund SGOV pro rata" if k != "SGOV" else "raise SGOV to 35%"} for k in IPS]
write("event_t1_defend", {
    "asof_date": "2029-10-31", "run_date": "2029-11-01", "data_timestamp": "2029-10-31T16:00:00-04:00", "run_type": "event",
    "rebalance_due": True, "rebalance_reasons": ["T1 changed state"],
    "holdings": holdings(drifted(151_700.0, {"SPMO": 0.34, "QUAL": 0.41, "SGOV": 0.055}), 260.0),
    "triggers": [
        trig("T1", "fired", {"t1_sp500_dd": 0.114, "above_sma10": False, "stage_before": "normal",
                             "stage_after": "defensive", "sgov_level": 0.35}),
        trig("T2", "not_fired", {"months_trailing": 1, "window_months": 3, "total_difference": -0.006}),
        trig("T3", "pending_review", {"names": {"SHOP": {"failed": 2}}, "pending_review": ["SHOP"],
                                      "active_cuts": []}),
        trig("T4", "not_fired", {"t4_relpb_z": 0.9, "t4_relpb_d12": -0.094311, "rise_12m_pct": -0.09}),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "not_scheduled", {}, reason="T6 not started: glide path begins 2030-10-01 (Q4 2030)."),
    ],
    "targets": {"weights": rnd(t1), "base": "ips", "base_weights": rnd(IPS), "adjustments": adj},
})

# F) January 2033: T5 transfer at the end of the glide path. Targets are Phase 3's post-transfer
#    weights at research fraction 26/27 (10.93/49.63/33.89/5.56, not the full 10/50/35/5 end mix),
#    applied by Phase 4 to the remaining Section B value. Holdings were built at the old full end mix.
#    Phase 3's plan_transfer sales (SGOV first) stay in targets.notes.t5_transfer for reference only;
#    which holdings Phase 4 sells is its t5_funding setting (default proportional_overweight, the
#    Claire-approved deviation from PRD §T5: QUAL, SGOV and SPMO are overweight here, the growth
#    sleeve is underweight and is not bought in the transfer run).
base = glide(10)
total = 248_000.0
hold = holdings({k: total * v * 0.996 for k, v in base.items()}, 300.0)
V = sum(p["shares"] * p["price"] for p in hold["positions"].values()) + hold["cash"]
A_2033 = 416_862.0
targets_f = phase3("2032-12-31", "2033-01-03",
                   {k: p["shares"] * p["price"] for k, p in hold["positions"].items()}, A_2033)
T = targets_f["transfer_to_section_a"]
assert abs(T - 41_250.0) < 1e-6, T  # R 458,112 - A 416,862
write("jan2033_t5_transfer", {
    "asof_date": "2032-12-31", "run_date": "2033-01-03", "data_timestamp": "2032-12-31T16:00:00-05:00", "run_type": "quarterly",
    "section_a_value": 416_862.0,
    "holdings": hold,
    "triggers": [
        trig("T1", "not_fired", {"t1_sp500_dd": 0.05, "above_sma10": True, "stage_after": "normal"}),
        trig("T2", "not_fired", {"months_trailing": 0, "window_months": 3, "total_difference": 0.004}),
        trig("T3", "not_fired", {}, reason="T3 not fired: no 2-of-3 fails"),
        trig("T4", "not_fired", {"t4_relpb_z": 0.7, "t4_relpb_d12": 0.019803, "rise_12m_pct": 0.02}),
        trig("T5", "fired", {"year": 2033, "section_a_value": 416862.0, "section_b_value": V,
                             "reserve": 458112.0, "shortfall": T, "transfer": T}),
        trig("T6", "fired", {"step": 10, "steps": 10, "step_label": "10 of 10"}),
    ],
    "targets": targets_f,
})
# G) Month-end 2030-02-28: T1 released (S&P back above 10-month MA) -> redeploy SGOV to target
write("monthly_t1_redeploy", {
    "asof_date": "2030-02-28", "run_date": "2030-03-01", "data_timestamp": "2030-02-28T16:00:00-05:00", "run_type": "event",
    "rebalance_due": True, "rebalance_reasons": ["T1 released"],
    "holdings": holdings({k: 158_000.0 * (0.35 if k == "SGOV" else v * 0.65 / 0.95) for k, v in IPS.items()}, 200.0),
    "triggers": [
        trig("T1", "released", {"t1_sp500_dd": 0.062, "above_sma10": True, "stage_before": "defensive",
                                "stage_after": "normal", "sgov_level": 0.0}),
        trig("T2", "not_fired", {"months_trailing": 0, "window_months": 3, "total_difference": 0.01}),
        trig("T3", "not_scheduled", {}, reason="T3 not checked: no new quarterly fundamentals"),
        trig("T4", "not_fired", {"t4_relpb_z": 0.8, "t4_relpb_d12": -0.040822, "rise_12m_pct": -0.04}),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "not_scheduled", {}, reason="T6 not started: glide path begins 2030-10-01 (Q4 2030)."),
    ],
    "targets": {"weights": rnd(IPS), "base": "ips", "base_weights": rnd(IPS), "adjustments": []},
})

# H) Month-end 2031-02-28: T2 hold still active, T6 active, nothing changed state -> no trade
write("monthly_active_hold", {
    "asof_date": "2031-02-28", "run_date": "2031-03-03", "data_timestamp": "2031-02-28T16:00:00-05:00", "run_type": "monthly",
    "holdings": holdings(drifted(214_000.0, {"SPMO": 0.20, "QUAL": 0.51, "SGOV": 0.115}), 600.0),
    "triggers": [
        trig("T1", "not_fired", {"t1_sp500_dd": 0.03, "above_sma10": True, "stage_after": "normal"}),
        trig("T2", "active", {"start_month": "2031-01", "end_month": "2031-07"}),
        trig("T3", "not_scheduled", {}, reason="T3 not checked: no new quarterly fundamentals"),
        trig("T4", "not_fired", {"t4_relpb_z": 1.25, "t4_relpb_d12": 0.067659, "rise_12m_pct": 0.07}),
        trig("T5", "not_scheduled", {}, reason="T5 not checked: runs each January from 2029 to 2033."),
        trig("T6", "active", {"step": 2, "steps": 10, "step_label": "2 of 10"}),
    ],
    "targets": phase3("2031-02-28", "2031-03-03", t2_active=True),  # off-cycle: keeps the Dec 2030 value
})
print("fixtures written to", HERE)
