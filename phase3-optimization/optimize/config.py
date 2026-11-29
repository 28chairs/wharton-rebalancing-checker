"""Phase 3 constants. Every number is taken from the PRD or the research docs.

Sources (all under /workspace/wharton/):
  PRD  = rebalancing-checker-prd.md
  OPT  = optimized-triggers.md
  BRN  = rebalancing-checker-brainstorm.md
  BT   = backtest/configs.py, backtest/engine.py, backtest/mc_t5.py

NOTE FOR PHASE 2 (Nova): PRD Phase 2 says "thresholds live in one file". When
Phase 2's config lands, these values should be read from (or merged into) that
file. Every function here also accepts an explicit `cfg` override, so nothing
below is hard-wired into the math.
"""
from __future__ import annotations

from copy import deepcopy

# ---------------------------------------------------------------- holdings
# PRD §2 table "Holding / Target weight": SPMO 35, QUAL 40, growth 20, SGOV 5.
# PRD §2 slice table: name-level growth-sleeve weights (% of Section B).
AI_IT_SLICE = {"MSFT": 0.030, "AVGO": 0.025, "TSM": 0.025, "ANET": 0.020}          # PRD §2, sums to 10%
LAURA_SLICE = {"ADBE": 0.025, "NWSA": 0.015, "ADSK": 0.015, "SHOP": 0.015,
               "FIG": 0.010, "SCHL": 0.010, "DUOL": 0.010}                          # PRD §2, sums to 10%
SLEEVE_NAMES = tuple(AI_IT_SLICE) + tuple(LAURA_SLICE)
ETFS = ("SPMO", "QUAL", "SGOV")

BASE_TARGETS = {"SPMO": 0.35, "QUAL": 0.40, "SGOV": 0.05, **AI_IT_SLICE, **LAURA_SLICE}  # PRD §2

DEFAULTS = {
    "base_targets": BASE_TARGETS,
    # ------------------------------------------------------------ T1
    # PRD §4 T1 / OPT §1 / BT configs.opt: tiers=[(0.10,0.35),(0.15,0.50)]
    "t1_sgov_by_tier": {1: 0.35, 2: 0.50},
    # ------------------------------------------------------------ T2
    # PRD §4 T2: shift 10 percentage points SPMO -> QUAL; MV tilt capped at the same 10 points.
    "t2_shift": 0.10,
    "t2_mv_cap": 0.10,
    # Not given in PRD. lambda = 4 is the risk-aversion used in BRN's T2 worked
    # example ("made-up inputs"). Logged only; never changes the weights. FLAGGED.
    "t2_mv_risk_aversion": 4.0,
    # Momentum haircut k in mu_M' = mu_M - k*|sum x| (BRN T2). BRN gives no value; 0 = no haircut. FLAGGED.
    "t2_mv_momentum_haircut_k": 0.0,
    # Minimum monthly observations before the MV tilt is computed (data-quality rule PRD §6:
    # never guess). Not in PRD; 12 = one year of month-ends. FLAGGED.
    "t2_mv_min_obs": 12,
    # ------------------------------------------------------------ T3
    # PRD §4 T3: halve the name, proceeds to QUAL. (OPT adds "exit if 3 of 3"; PRD wins -> halve.)
    "t3_cut_fraction": 0.5,
    "t3_min_fails": 2,  # PRD §4 T3 "at least 2 of 3"
    # ------------------------------------------------------------ T4
    # PRD §4 T4: growth sleeve 20% -> 10% = 50% pro-rata trim (OPT: "Trim 50% of the growth sleeve"; BT trim=0.5).
    "t4_trim_fraction": 0.5,
    # ------------------------------------------------------------ T5
    # PRD §4 T5 / BRN: R = PV of ten $50,000 annuity-due payments at 2% = $458,112.
    "t5_reserve": 458_112.0,
    "t5_payment": 50_000.0, "t5_payments": 10, "t5_reserve_yield": 0.02,
    # BRN/OPT: L_t = 300,000 * 1.07^(t-2027); watch if FR < 0.95 and A*(1.05)^(2033-t) < R.
    "t5_path_start_value": 300_000.0, "t5_path_start_year": 2027, "t5_path_growth": 0.07,
    "t5_watch_fr": 0.95, "t5_projection_growth": 0.05,
    "t5_watch_years": (2029, 2030, 2031, 2032),   # PRD §4 T5 "each January, 2029-2032"
    "t5_transfer_year": 2033, "t5_transfer_month": 1,  # PRD §4 T5 "January 2033 only"
    # ------------------------------------------------------------ T6
    # PRD §4 T6 / OPT §1: start Q4 2030 (t = 2030.75); end 10/50/5/35 (SPMO/QUAL/Growth/SGOV) by Jan 2033.
    "t6_start": (2030, 4),            # (year, quarter)
    "t6_end": (2033, 1),              # Jan 2033 = start of 2033 Q1
    "t6_end_mix": {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35},
    # ------------------------------------------------------------ checks
    "name_cap": 0.03,                 # PRD §8 "No single sleeve name goes above 3% of Section B"
    "tolerance": 1e-9,
    # Order of T1 scaling vs T4/T2/T3 point shifts. "after_shifts" = BT engine.py and OPT
    # conflict rules 2-3 (shift on the full-equity mix, then T1 scales equities). FLAGGED.
    "t1_scaling": "after_shifts",
}


def get_cfg(overrides: dict | None = None) -> dict:
    cfg = deepcopy(DEFAULTS)
    if overrides:
        cfg.update(deepcopy(overrides))
    return cfg
