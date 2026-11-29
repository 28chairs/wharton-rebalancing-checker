"""Regenerate the Phase 4 JSON fixtures:  python make_fixtures.py

These stand in for Phase 2 (trigger results) and Phase 3 (target weights)
output until those modules exist. Prices are real closes from
data/yf_close.csv on 2026-11-27; holdings and trigger values are hypothetical.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).parent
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
    "T6": "From Q4 2030, linear quarterly glide to 10/50/5/35 by Jan 2033",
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


def glide(q, of=9):
    f = q / of
    w = {"SPMO": 0.35 + (FINAL["SPMO"] - 0.35) * f, "QUAL": 0.40 + (FINAL["QUAL"] - 0.40) * f,
         "SGOV": 0.05 + (FINAL["SGOV"] - 0.05) * f}
    g = 0.20 + (FINAL["growth"] - 0.20) * f
    for k in SLEEVE:
        w[k] = IPS[k] / 0.20 * g
    return w


def rnd(w):
    w = {k: round(v, 8) for k, v in w.items()}
    w["QUAL"] = round(w["QUAL"] + 1 - sum(w.values()), 8)  # put rounding dust in QUAL
    return w


def trig(tid, status, observed=None, summary="", skip_reason="", state=None):
    return {"id": tid, "status": status, "condition": COND[tid], "observed": observed or {},
            "summary": summary, "skip_reason": skip_reason, "state": state or {}}


def write(name, d):
    (HERE / f"{name}.json").write_text(json.dumps(d, indent=2) + "\n")


# A) Quarter-end 2031-01-02: T6 glide quarter 2 of 9 + T2 momentum shift (mirrors PRD Section 7 example)
base = glide(2)
target = dict(base)
target["SPMO"] -= 0.10
target["QUAL"] += 0.10
total = 212_400.0
write("quarterly_t6_t2", {
    "run_date": "2031-01-02", "data_timestamp": "2030-12-31T16:00:00-05:00", "run_type": "quarterly",
    "section_a_value": 418_900.0,
    "holdings": holdings(drifted(total, {"SPMO": 0.31, "QUAL": 0.41, "SGOV": 0.085}), 850.0),
    "triggers": [
        trig("T1", "not_fired", {"sp500_drawdown_pct": -4.1, "above_10m_ma": True}),
        trig("T2", "fired", {"months_trailing": 3, "cum_shortfall_pct": -1.8, "hold_ends": "2031-07"},
             state={"hold_months_left": 6}),
        trig("T3", "not_fired", {"names": {"ADSK": {"fails": 1}, "FIG": {"fails": 1}}},
             summary="no 2-of-3 fails"),
        trig("T4", "not_fired", {"z": 1.2, "rel_pb_12m_change_pct": 6.0}),
        trig("T5", "not_fired", {"a_pct_of_path": 98.0}),
        trig("T6", "fired", {"quarter": 2, "of": 9}),
    ],
    "targets": {"weights": rnd(target), "base": "glide", "base_weights": rnd(base),
                "glide_step": {"quarter": 2, "of": 9},
                "adjustments": [{"trigger": "T2", "ticker": "SPMO", "delta": -0.10, "note": "6-month hold"},
                                {"trigger": "T2", "ticker": "QUAL", "delta": 0.10, "note": "shift ends 2031-07"}],
                "notes": {"t2_mv_tilt_pp": -7.3}},
})

# B) Quarter-end 2029-03-30, no trigger fired: plain quarterly rebalance back to IPS targets
write("quarterly_no_signal", {
    "run_date": "2029-03-30", "data_timestamp": "2029-03-30T16:00:00-04:00", "run_type": "quarterly",
    "section_a_value": 331_500.0,
    "holdings": holdings(drifted(163_250.0, {"SPMO": 0.372, "QUAL": 0.388, "SGOV": 0.043}), 410.0),
    "triggers": [
        trig("T1", "not_fired", {"sp500_drawdown_pct": -2.7, "above_10m_ma": True}),
        trig("T2", "not_fired", {"months_trailing": 1, "cum_shortfall_pct": -0.4}),
        trig("T3", "not_fired", {"names": {"ADSK": {"fails": 1}}}, summary="no 2-of-3 fails"),
        trig("T4", "not_fired", {"z": 1.13, "rel_pb_12m_change_pct": -1.5}),
        trig("T5", "not_fired", {"a_pct_of_path": 101.2}),
        trig("T6", "not_fired", {}, summary="starts Q4 2030"),
    ],
    "targets": {"weights": rnd(IPS), "base": "ips", "base_weights": rnd(IPS), "adjustments": []},
})

# C) Month-end 2029-05-31, no trigger fired: no signal, no trade
write("monthly_no_signal", {
    "run_date": "2029-05-31", "data_timestamp": "2029-05-31T16:00:00-04:00", "run_type": "monthly",
    "holdings": holdings(drifted(166_000.0, {"SPMO": 0.36, "QUAL": 0.395, "SGOV": 0.048}), 300.0),
    "triggers": [
        trig("T1", "not_fired", {"sp500_drawdown_pct": -1.9, "above_10m_ma": True}),
        trig("T2", "not_fired", {"months_trailing": 0, "cum_shortfall_pct": 0.0}),
        trig("T3", "skipped", skip_reason="no new quarterly fundamentals this month"),
        trig("T4", "not_fired", {"z": 1.05, "rel_pb_12m_change_pct": -0.8}),
        trig("T5", "not_fired", {}, summary="January-only check"),
        trig("T6", "not_fired", {}, summary="starts Q4 2030"),
    ],
    "targets": {"weights": rnd(IPS), "base": "ips", "base_weights": rnd(IPS), "adjustments": []},
})

# D) Quarter-end 2029-06-29: T3 fires on NWSA and SHOP (halve -> QUAL); T4 skipped on stale data
t3 = dict(IPS)
t3["NWSA"] = 0.0075
t3["SHOP"] = 0.0075
t3["QUAL"] += 0.015
write("quarterly_t3", {
    "run_date": "2029-06-29", "data_timestamp": "2029-06-29T16:00:00-04:00", "run_type": "quarterly",
    "holdings": holdings(drifted(168_900.0, {"SPMO": 0.355, "QUAL": 0.395, "SGOV": 0.05}), 520.0),
    "triggers": [
        trig("T1", "not_fired", {"sp500_drawdown_pct": -3.3, "above_10m_ma": True}),
        trig("T2", "not_fired", {"months_trailing": 2, "cum_shortfall_pct": -1.1}),
        trig("T3", "fired", {"names": {
            "NWSA": {"fails": 2, "eps_chg_pct": -50.2, "roe_chg_pts": -6.7, "debt_ebitda_chg": -0.29},
            "SHOP": {"fails": 2, "eps_chg_pct": -39.5, "roe_chg_pts": -8.3, "debt_ebitda_chg": -0.74}}}),
        trig("T4", "skipped", skip_reason="tech P/B series stale (last point 2029-03)"),
        trig("T5", "not_fired", {}, summary="January-only check"),
        trig("T6", "not_fired", {}, summary="starts Q4 2030"),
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
    "run_date": "2029-10-31", "data_timestamp": "2029-10-31T16:00:00-04:00", "run_type": "event",
    "holdings": holdings(drifted(151_700.0, {"SPMO": 0.34, "QUAL": 0.41, "SGOV": 0.055}), 260.0),
    "triggers": [
        trig("T1", "fired", {"sp500_drawdown_pct": -11.4, "tier": 1, "sgov_level_pct": 35, "above_10m_ma": False},
             state={"mode": "defend"}),
        trig("T2", "not_fired", {"months_trailing": 1, "cum_shortfall_pct": -0.6}),
        trig("T3", "not_fired", {}, summary="no new fundamentals"),
        trig("T4", "not_fired", {"z": 0.9, "rel_pb_12m_change_pct": -9.0}),
        trig("T5", "not_fired", {}, summary="January-only check"),
        trig("T6", "not_fired", {}, summary="starts Q4 2030"),
    ],
    "targets": {"weights": rnd(t1), "base": "ips", "base_weights": rnd(IPS), "adjustments": adj},
})

# F) January 2033: T5 transfer (SGOV first) at the end of the glide path
base = glide(9)
total = 248_000.0
hold = holdings({k: total * v * 0.996 for k, v in base.items()}, 300.0)
V = sum(p["shares"] * p["price"] for p in hold["positions"].values()) + hold["cash"]
T = 41_250.0
rem = V - T
t5 = {k: (base[k] * V - T) / rem if k == "SGOV" else base[k] * V / rem for k in base}
write("jan2033_t5_transfer", {
    "run_date": "2033-01-03", "data_timestamp": "2032-12-31T16:00:00-05:00", "run_type": "quarterly",
    "section_a_value": 416_862.0,
    "holdings": hold,
    "triggers": [
        trig("T1", "not_fired", {"sp500_drawdown_pct": -5.0, "above_10m_ma": True}),
        trig("T2", "not_fired", {"months_trailing": 0, "cum_shortfall_pct": 0.0}),
        trig("T3", "not_fired", {}, summary="no 2-of-3 fails"),
        trig("T4", "not_fired", {"z": 0.7, "rel_pb_12m_change_pct": 2.0}),
        trig("T5", "fired", {"a_pct_of_path": 88.5, "projected_gap": T, "reserve": 458112, "section_a": 416862}),
        trig("T6", "fired", {"quarter": 9, "of": 9}),
    ],
    "targets": {"weights": rnd(t5), "base": "glide", "base_weights": rnd(base),
                "glide_step": {"quarter": 9, "of": 9}, "transfer_to_section_a": T,
                "adjustments": [], "notes": {"t5_transfer": f"min(shortfall ${T:,.0f}, B) from SGOV first"}},
})
print("fixtures written to", HERE)
