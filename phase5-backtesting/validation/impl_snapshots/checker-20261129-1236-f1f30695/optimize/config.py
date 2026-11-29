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

import tomllib
from copy import deepcopy
from datetime import date
from pathlib import Path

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
    # T3 when all 3 tests fail: OPT says exit, PRD says halve -> PRD wins (matches thresholds.toml).
    "t3_cut_fraction_all_three": 0.5,
    # Order of T1 vs the T4/T2/T3 point shifts. Coordinator decision (2026-11-29): default =
    # what /workspace/wharton/backtest/engine.py does, so Phase 5 reproduces the research:
    # run() builds tw = glide(i) -> T4 trim (tw[2] -> QUAL) -> T2 shift (tw[0] -> QUAL) ->
    # T1 defend: c = max(tw[3], tier SGOV); tw[:3] = eq * (1 - c) / eq.sum()  (T1 LAST).
    #   "backtest"    (default) = T4/T3/T2 shift the full-equity mix, then T1 scales equities.
    #                             Also OPT conflict rule 2 ("QUAL can reach 60% before T1 scales").
    #   "prd_literal" (switch)  = PRD §5 wording: T6, T1, then T4/T2/T3 on the remaining equities.
    # Only T2 gives a different answer (T4/T3 are proportional). Phase 3 owns this choice, so
    # thresholds.toml [resolver].equity_adjustment_mode is NOT applied (only reported in notes).
    "equity_adjustment_mode": "backtest",
    # T6 glide mode. Coordinator decision (2026-11-29, after Phase 5 validation/VARIANCE.md
    # root cause B): default = the research's monthly linear glide, so Phase 5 reproduces it.
    #   "research_monthly" (default) = a = clip((m - 33) / 27, 0, 1), m = months since 2028-01
    #       (BT results2.py glide_fn: a = (i - sm)/(60 - sm), sm = 33; mc_t5.py bw(m)). engine.py
    #       run() evaluates glide(i) at the close of month i and rebalances there at quarter-ends
    #       (per.month in 3/6/9/12) -> m = 35, 38, ..., 59. Here: evaluated at the latest
    #       quarter-end data month <= asof_date (the checker trades quarterly).
    #   "quarterly_steps" = 10 equal quarterly steps: 2030Q4 = 1/10, ..., 2033Q1 = 10/10
    #       (was t6_convention "ten_step").
    #   "quarterly_steps_ends_q4_2032" = 9 steps: 2030Q4 = 1/9, ..., 2032Q4 = 9/9
    #       (was "nine_step_ends_q4_2032", earlier "prd_sample").
    # The old t6_convention "backtest" (k/9 at quarter starts) is removed: it lagged the research
    # by two months (VARIANCE.md). Old key/values raise with a hint (targets.glide_mode).
    "glide_mode": "research_monthly",
    # research_monthly: month 0 of the research windows = Jan 2028 (case: Section B deposited at
    # the start of 2028; validation/PHASE4_CONTRACT.md "month k = 2028-01 + k"). Start / end
    # months come from t6_start (2030Q4 -> Oct 2030 = m 33) and t6_end (2033Q1 -> Jan 2033 = m 60).
    "t6_research_month0": (2028, 1),
    # Which month m is evaluated for a trade: "data_month" (default) = the quarter-end data month
    # (asof_date), exactly as engine.py; "trade_month" (switch) = the quarter-start month of the
    # trade date (run_date), which reaches a = 1 on the January 2033 trade but runs 1/27 ahead of
    # the research at every trade.
    "t6_research_eval": "data_month",
}

# Shared single config file (PRD §11 Phase 2: "thresholds live in one file"), owned by
# Phase 2. Read-only here. When present, its values override DEFAULTS above.
SHARED_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "thresholds.toml"


def _quarter_of(iso: str) -> tuple:
    d = date.fromisoformat(iso)
    return (d.year, (d.month - 1) // 3 + 1)


def shared_overrides(path: Path | str | None = None) -> dict:
    """Map config/thresholds.toml onto this module's keys. Raises if the file is unreadable
    (never fall back silently). Returns {} if the file does not exist."""
    path = Path(path) if path else SHARED_CONFIG_PATH
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        t = tomllib.load(f)
    o: dict = {}
    pf = t.get("portfolio", {})
    if "targets" in pf and "growth_sleeve" in pf:
        o["base_targets"] = {**{k: float(v) for k, v in pf["targets"].items()},
                             **{k: float(v) for k, v in pf["growth_sleeve"].items()}}
    if "max_single_sleeve_name" in pf:
        o["name_cap"] = float(pf["max_single_sleeve_name"])
    t1 = t.get("t1", {})
    if "sgov_defensive" in t1 and "sgov_escalation" in t1:
        o["t1_sgov_by_tier"] = {1: float(t1["sgov_defensive"]), 2: float(t1["sgov_escalation"])}
    m = {("t2", "shift_points"): "t2_shift", ("t2", "mv_tilt_cap_points"): "t2_mv_cap",
         ("t3", "cut_fraction"): "t3_cut_fraction", ("t3", "min_failed_tests"): "t3_min_fails",
         ("t3", "cut_fraction_all_three_fail"): "t3_cut_fraction_all_three",
         ("t4", "trim_fraction"): "t4_trim_fraction",
         ("t5", "reserve"): "t5_reserve", ("t5", "growth_path_base_value"): "t5_path_start_value",
         ("t5", "growth_path_base_year"): "t5_path_start_year", ("t5", "growth_path_rate"): "t5_path_growth",
         ("t5", "watch_funded_ratio"): "t5_watch_fr", ("t5", "projection_rate"): "t5_projection_growth",
         ("t5", "action_year"): "t5_transfer_year", ("t5", "check_month"): "t5_transfer_month",
         # Phase 3 owns conflict resolution: the toml value is kept for information only.
         ("resolver", "equity_adjustment_mode"): "_shared_equity_adjustment_mode"}
    for (sec, key), mine in m.items():
        if key in t.get(sec, {}):
            o[mine] = t[sec][key]
    if "watch_years" in t.get("t5", {}):
        o["t5_watch_years"] = tuple(t["t5"]["watch_years"])
    t6 = t.get("t6", {})
    if "start" in t6:
        o["t6_start"] = _quarter_of(t6["start"])
    if "end" in t6:
        o["t6_end"] = _quarter_of(t6["end"])
    if "end_weights" in t6:
        o["t6_end_mix"] = {k: float(v) for k, v in t6["end_weights"].items()}
    return o


def get_cfg(overrides: dict | None = None, use_shared: bool = True) -> dict:
    """DEFAULTS <- config/thresholds.toml (if present) <- explicit overrides.
    A dict that already came out of get_cfg is passed through unchanged."""
    if overrides and overrides.get("_resolved"):
        return overrides
    cfg = deepcopy(DEFAULTS)
    if use_shared:
        cfg.update(shared_overrides())
    cfg["_resolved"] = True
    if overrides:
        cfg.update(deepcopy(overrides))
    return cfg
