"""Turn Phase 2 trigger states into Section B target weights (PRD §11 Phase 3).

Application order (PRD §5 priority + conflict rules; optimized-triggers.md §1 conflict
rules; backtest/engine.py):
  1. T6 glide sets the base mix (calendar).
  1b. [mode "prd_literal", default] T1 sets the SGOV level here (PRD §5 "after 6 and 1").
  2. T4 trim and T3 halving cut growth names; per name the LARGER cut applies once
     (PRD §5 "Overlapping cuts"). Proceeds -> QUAL.
  3. T2 shifts 10 points SPMO -> QUAL (MV tilt logged only).
  4. [mode "backtest"] T1 runs here instead, scaling the shifted equities.
T1 always sets SGOV = max(glide SGOV, tier SGOV) and scales SPMO/QUAL/growth pro-rata.
T5 is a dollar transfer, see transfer.py.
"""
from __future__ import annotations

from datetime import date

from .checks import check_weights
from .config import SLEEVE_NAMES, get_cfg
from .dates import implied_trade_date
from .mean_variance import mv_tilt
from .schema import Step, TargetResult, TriggerStates



def _qidx(year: int, quarter: int) -> int:
    return year * 4 + (quarter - 1)


T6_CONVENTIONS = ("ten_step", "nine_step_ends_q4_2032", "backtest")


def _t6_conv(cfg: dict) -> str:
    conv = cfg["t6_convention"]
    if conv not in T6_CONVENTIONS:
        hint = " ('prd_sample' was renamed 'nine_step_ends_q4_2032')" if conv == "prd_sample" else ""
        raise ValueError(f"unknown t6_convention {conv!r}; use one of {T6_CONVENTIONS}{hint}")
    return conv


def glide_total_steps(cfg: dict | None = None) -> int:
    """Number of quarterly steps from base to the end mix.

    span = quarters from the glide start (2030Q4) to the end quarter (2033Q1) = 9.
      "ten_step" (default): moves in 2030Q4, 2031Q1, ..., 2032Q4 AND 2033Q1 -> span + 1 = 10
      "nine_step_ends_q4_2032", "backtest": span = 9
    """
    cfg = get_cfg(cfg)
    span = _qidx(*cfg["t6_end"]) - _qidx(*cfg["t6_start"])
    return span + 1 if _t6_conv(cfg) == "ten_step" else span


def glide_step(run_date: date, cfg: dict | None = None) -> int:
    """Glide step 0..N for the calendar quarter containing the TRADE date `run_date`
    (fraction = step/N). For a data date use glide_step_for_asof(asof_date).

    cfg["t6_convention"]:
      "ten_step" (default, coordinator decision 2026-11-29; PRD §4 T6 "by January 2033"):
          N = 10, +1/10 of the base->end gap per quarter. 2030Q4 -> 1 (first move),
          2031Q1 -> 2, ..., 2032Q4 -> 9, 2033Q1 (January 2033) -> 10 = 10/50/5/35.
      "nine_step_ends_q4_2032" (formerly "prd_sample"): N = 9. 2030Q4 -> 1, 2031Q1 -> 2,
          ..., 2032Q4 -> 9 = end mix (one quarter early).
      "backtest": N = 9. 2030Q4 -> 0 (no move), 2031Q1 -> 1, ..., 2033Q1 -> 9. Matches
          backtest/results2.py & mc_t5.py (a = (m - 33)/27, month 33 = Oct 2030,
          month 60 = Jan 2033) at each quarter start.
    """
    cfg = get_cfg(cfg)
    q = _qidx(run_date.year, (run_date.month - 1) // 3 + 1)
    elapsed = q - _qidx(*cfg["t6_start"])
    if _t6_conv(cfg) != "backtest":
        elapsed += 1
    return max(0, min(glide_total_steps(cfg), elapsed))


def glide_step_for_asof(asof_date: date, cfg: dict | None = None) -> int:
    """Glide step for trades made after data date `asof_date` (dates.py convention):
    the step of the quarter containing the next trading day after asof_date. asof 2030-12-31 -> 2/10."""
    return glide_step(implied_trade_date(asof_date), cfg)


def sleeves_of(weights: dict) -> dict:
    return {
        "SPMO": weights.get("SPMO", 0.0),
        "QUAL": weights.get("QUAL", 0.0),
        "GROWTH": sum(weights.get(n, 0.0) for n in SLEEVE_NAMES),
        "SGOV": weights.get("SGOV", 0.0),
    }


def glide_weights(step: int, cfg: dict | None = None) -> dict:
    """Name-level weights at glide step `step` (linear between base and end mix).
    Growth names keep their PRD §2 proportions (scaled pro-rata)."""
    cfg = get_cfg(cfg)
    base = dict(cfg["base_targets"])
    n = glide_total_steps(cfg)
    a = max(0, min(n, step)) / n
    bs = sleeves_of(base)
    end = cfg["t6_end_mix"]
    tgt = {k: (1 - a) * bs[k] + a * end[k] for k in bs}
    out = {"SPMO": tgt["SPMO"], "QUAL": tgt["QUAL"], "SGOV": tgt["SGOV"]}
    g_scale = tgt["GROWTH"] / bs["GROWTH"] if bs["GROWTH"] > 0 else 0.0
    for nme in SLEEVE_NAMES:
        if nme in base:
            out[nme] = base[nme] * g_scale
    return out


def _apply_t1(w: dict, tier: int, cfg: dict, steps: list, notes: list) -> dict:
    levels = cfg["t1_sgov_by_tier"]
    if tier not in levels:
        raise ValueError(f"t1_tier must be 0 or one of {sorted(levels)}, got {tier}")
    tier_sgov = levels[tier]
    cur = w["SGOV"]
    c = max(cur, tier_sgov)  # PRD §5 "use the higher of the two"; OPT rule 1: never added
    if c == cur:
        notes.append(f"T1 tier {tier} SGOV {tier_sgov:.0%} <= current/glide SGOV {cur:.2%}; glide level kept")
        steps.append(Step("T1", f"tier {tier}: SGOV stays {cur:.2%} (max(glide {cur:.2%}, T1 {tier_sgov:.0%}))", dict(w)))
        return w
    eq = 1.0 - cur
    scale = (1.0 - c) / eq if eq > 0 else 0.0
    out = {k: (v * scale if k != "SGOV" else c) for k, v in w.items()}
    steps.append(Step("T1", f"tier {tier}: SGOV {cur:.2%} -> {c:.2%}; SPMO/QUAL/growth cut pro-rata x{scale:.4f}", dict(out)))
    return out


def build_targets(states: TriggerStates, cfg: dict | None = None) -> TargetResult:
    """Pure function: trigger states in, target weights + audit trail out."""
    cfg = get_cfg(cfg)
    steps, notes = [], []
    total = glide_total_steps(cfg)
    step = states.t6_step if states.t6_step is not None else glide_step(states.trade_date, cfg)
    if not 0 <= step <= total:
        raise ValueError(f"t6_step must be in [0, {total}], got {step}")

    # 1. T6 glide / base
    w = glide_weights(step, cfg)
    if step == 0:
        steps.append(Step("BASE", "PRD §2 targets 35/40/20/5 (glide not started)", dict(w)))
    else:
        s = sleeves_of(w)
        steps.append(Step("T6", f"glide step {step} of {total} toward 10/50/5/35: "
                          f"SPMO {s['SPMO']:.2%} / QUAL {s['QUAL']:.2%} / growth {s['GROWTH']:.2%} / SGOV {s['SGOV']:.2%}", dict(w)))

    mode = cfg["equity_adjustment_mode"]
    if mode not in ("prd_literal", "backtest"):
        raise ValueError(f"unknown equity_adjustment_mode {mode!r}")
    shared_mode = cfg.get("_shared_equity_adjustment_mode")
    if shared_mode and shared_mode != mode and states.t1_tier and states.t2_active:
        notes.append(f"config/thresholds.toml [resolver] says {shared_mode!r} but Phase 3 uses {mode!r} "
                     "(Phase 3 owns this choice); the T1 + T2 weights follow Phase 3")
    if mode == "prd_literal" and states.t1_tier:
        w = _apply_t1(w, states.t1_tier, cfg, steps, notes)

    # 2. T4 + T3 growth cuts (larger cut once per name)
    t4f = cfg["t4_trim_fraction"] if states.t4_active else 0.0
    t3f = {}
    for name, r in (states.t3 or {}).items():
        if name not in SLEEVE_NAMES:
            raise ValueError(f"T3 name {name!r} is not a growth-sleeve name")
        if r.rereview:
            notes.append(f"T3 {name}: failed tests changed after the review; a person should look again")
        if r.fails >= cfg["t3_min_fails"]:
            if r.confirmed:
                if r.cut_fraction is not None and r.cut_fraction > cfg["t3_cut_fraction_all_three"] + 1e-12 \
                        and r.fails < 3:
                    # PRD halves; a deeper cut (reviewer "exit" = 1.0) is allowed only when all 3 fail
                    raise ValueError(f"T3 {name}: cut {r.cut_fraction} (exit) needs all 3 tests failed, got {r.fails}")
                if r.cut_fraction is not None:
                    t3f[name] = r.cut_fraction
                elif r.fails >= 3:
                    t3f[name] = cfg["t3_cut_fraction_all_three"]
                else:
                    t3f[name] = cfg["t3_cut_fraction"]
            else:
                notes.append(f"T3 {name}: {r.fails} of 3 fail but NOT human-confirmed; no cut (PRD §4 T3 gate)")
    if t4f:
        before_g = sleeves_of(w)["GROWTH"]
        cut = 0.0
        for n in SLEEVE_NAMES:
            if n in w:
                d = w[n] * t4f; w[n] -= d; cut += d
        w["QUAL"] += cut
        steps.append(Step("T4", f"growth sleeve {before_g:.2%} -> {before_g - cut:.2%} pro-rata across both slices; +{cut:.2%} to QUAL", dict(w)))
    if t3f:
        moved, parts = 0.0, []
        for n, f in t3f.items():
            extra = max(0.0, f - t4f)           # already cut by t4f; only the excess applies
            if extra == 0.0:
                parts.append(f"{n} (cut already covered by T4)")
                continue
            orig = w[n] / (1 - t4f) if t4f < 1 else 0.0  # pre-cut weight
            d = orig * extra
            w[n] -= d; moved += d
            parts.append(f"{n} {orig:.2%} -> {w[n]:.2%}")
        w["QUAL"] += moved
        steps.append(Step("T3", "halve confirmed names: " + ", ".join(parts) + f"; +{moved:.2%} to QUAL", dict(w)))

    # 3. T2 shift (+ MV log)
    mv = None
    if states.t2_active:
        if states.t2_mv is not None:
            mv = mv_tilt(states.t2_mv.spmo, states.t2_mv.qual, w["SPMO"], w["QUAL"],
                         states.t2_mv.spmo_minus_spx_3m, cfg)
        else:
            mv = {"status": "skipped", "reason": "no trailing returns supplied"}
        sh = min(cfg["t2_shift"], w["SPMO"])
        if sh < cfg["t2_shift"]:
            notes.append(f"T2 shift limited to SPMO weight {sh:.2%}")
        b_s, b_q = w["SPMO"], w["QUAL"]
        w["SPMO"] -= sh; w["QUAL"] += sh
        steps.append(Step("T2", f"SPMO {b_s:.2%} -> {w['SPMO']:.2%}, QUAL {b_q:.2%} -> {w['QUAL']:.2%} (fixed {cfg['t2_shift']:.0%} shift, 6-month hold)", dict(w)))

    # 4. T1
    if mode == "backtest" and states.t1_tier:
        w = _apply_t1(w, states.t1_tier, cfg, steps, notes)

    w = {k: (0.0 if abs(v) < 1e-15 else v) for k, v in w.items()}
    return TargetResult(asof_date=states.asof_date, run_date=states.trade_date, weights=w, sleeves=sleeves_of(w), steps=steps,
                        mv_tilt=mv, checks=check_weights(w, cfg), notes=notes)
