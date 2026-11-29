"""Turn Phase 2 trigger states into Section B target weights (PRD §11 Phase 3).

Application order (PRD §5 priority + conflict rules; optimized-triggers.md §1 conflict
rules; backtest/engine.py):
  1. T6 glide sets the base mix (glide_mode; default "research_monthly").
  1b. [mode "prd_literal"] T1 sets the SGOV level here (PRD §5 "after 6 and 1").
  2. T4 trim and T3 halving cut growth names; per name the LARGER cut applies once
     (PRD §5 "Overlapping cuts"). Proceeds -> QUAL.
  3. T2 shifts 10 points SPMO -> QUAL (MV tilt logged only).
  4. [mode "backtest", default] T1 runs here instead, scaling the shifted equities.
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


GLIDE_MODES = ("research_monthly", "quarterly_steps", "quarterly_steps_ends_q4_2032")
_OLD_GLIDE_NAMES = {
    "ten_step": "quarterly_steps",
    "nine_step_ends_q4_2032": "quarterly_steps_ends_q4_2032",
    "prd_sample": "quarterly_steps_ends_q4_2032",
    "backtest": "research_monthly (the k/9 quarter-start version was removed: it lagged the "
                "research glide by two months, validation/VARIANCE.md root cause B)",
}


def glide_mode(cfg: dict | None = None) -> str:
    cfg = get_cfg(cfg)
    if "t6_convention" in cfg:
        old = cfg["t6_convention"]
        new = _OLD_GLIDE_NAMES.get(old, "one of " + ", ".join(GLIDE_MODES))
        raise ValueError(f"config key 't6_convention' was renamed 'glide_mode' (2026-11-29); "
                         f"t6_convention={old!r} -> glide_mode={new}")
    mode = cfg["glide_mode"]
    if mode not in GLIDE_MODES:
        hint = f" ({mode!r} was renamed: use {_OLD_GLIDE_NAMES[mode]})" if mode in _OLD_GLIDE_NAMES else ""
        raise ValueError(f"unknown glide_mode {mode!r}; use one of {GLIDE_MODES}{hint}")
    return mode


def glide_total_steps(cfg: dict | None = None) -> int:
    """Number of quarters in the glide LABEL ("quarter X of N", the field Phase 4 reads).

    span = quarters from the glide start (2030Q4) to the end quarter (2033Q1) = 9.
      "research_monthly", "quarterly_steps": trades in 2030Q4 ... 2033Q1 -> span + 1 = 10
      "quarterly_steps_ends_q4_2032": span = 9
    In research_monthly the label only names the trade quarter; the weights use glide_fraction.
    """
    cfg = get_cfg(cfg)
    span = _qidx(*cfg["t6_end"]) - _qidx(*cfg["t6_start"])
    return span if glide_mode(cfg) == "quarterly_steps_ends_q4_2032" else span + 1


def glide_step(run_date: date, cfg: dict | None = None) -> int:
    """Glide quarter label 0..N for the calendar quarter containing the TRADE date `run_date`.
    2030Q4 -> 1, 2031Q1 -> 2, ..., 2033Q1 -> 10 (N = 10; the ends_q4_2032 mode caps at 9 in 2032Q4).
    In the quarterly modes the glide fraction is step / N. In research_monthly it is NOT
    (see glide_fraction); the label is kept so Phase 4's "quarter X of N" still works.
    For a data date use glide_step_for_asof(asof_date)."""
    cfg = get_cfg(cfg)
    q = _qidx(run_date.year, (run_date.month - 1) // 3 + 1)
    elapsed = q - _qidx(*cfg["t6_start"]) + 1
    return max(0, min(glide_total_steps(cfg), elapsed))


def glide_step_for_asof(asof_date: date, cfg: dict | None = None) -> int:
    """Glide quarter label for trades made after data date `asof_date` (dates.py convention):
    the label of the quarter containing the next trading day after asof_date. asof 2030-12-31 -> 2."""
    return glide_step(implied_trade_date(asof_date), cfg)


def _midx(year: int, month: int, cfg: dict) -> int:
    y0, m0 = cfg["t6_research_month0"]
    return (year - y0) * 12 + (month - m0)


def research_fraction(m: int, cfg: dict | None = None) -> float:
    """Research glide a = clip((m - start) / (end - start), 0, 1); default start 33 (Oct 2030),
    end 60 (Jan 2033), i.e. (m - 33) / 27 (backtest/results2.py glide_fn, mc_t5.py bw)."""
    cfg = get_cfg(cfg)
    sy, sq = cfg["t6_start"]; ey, eq = cfg["t6_end"]
    start = _midx(sy, 3 * (sq - 1) + 1, cfg)
    end = _midx(ey, 3 * (eq - 1) + 1, cfg)
    return min(1.0, max(0.0, (m - start) / (end - start)))


def glide_fraction(asof_date: date | None = None, run_date: date | None = None,
                   cfg: dict | None = None) -> dict:
    """Glide position for one trade. Returns {mode, fraction, quarter, of, m, evaluated_month}.

    research_monthly ("data_month", default): m = months since 2028-01 of the latest quarter-end
      month (Mar/Jun/Sep/Dec) <= the data month. That is exactly engine.py: glide(i) is evaluated at
      the close of month i and the quarter-end rebalance happens at that close. The data month is
      asof_date's month; if only run_date is given, the month before run_date's month.
      Off-cycle (non-quarter-end) data dates keep the latest quarter-end value (quarterly checker).
    research_monthly ("trade_month" switch): m = the quarter-start month of the trade date.
    quarterly modes: fraction = glide_step(trade date) / N.
    """
    cfg = get_cfg(cfg)
    mode = glide_mode(cfg)
    if run_date is None:
        if asof_date is None:
            raise ValueError("glide_fraction needs asof_date or run_date")
        run_date = implied_trade_date(asof_date)
    n = glide_total_steps(cfg)
    label = glide_step(run_date, cfg)
    out = {"mode": mode, "quarter": label, "of": n, "m": None, "evaluated_month": None}
    if mode != "research_monthly":
        out["fraction"] = label / n
        return out
    ev = cfg["t6_research_eval"]
    if ev == "data_month":
        if asof_date is not None:
            y, mo = asof_date.year, asof_date.month
        else:
            y, mo = (run_date.year, run_date.month - 1) if run_date.month > 1 else (run_date.year - 1, 12)
        mo -= mo % 3                       # latest quarter-end month <= data month
        if mo == 0:
            y, mo = y - 1, 12
    elif ev == "trade_month":
        y, mo = run_date.year, run_date.month - (run_date.month - 1) % 3   # quarter-start month
    else:
        raise ValueError(f"unknown t6_research_eval {ev!r}; use 'data_month' or 'trade_month'")
    m = _midx(y, mo, cfg)
    out.update(m=m, evaluated_month=f"{y:04d}-{mo:02d}", fraction=research_fraction(m, cfg))
    return out


def sleeves_of(weights: dict) -> dict:
    return {
        "SPMO": weights.get("SPMO", 0.0),
        "QUAL": weights.get("QUAL", 0.0),
        "GROWTH": sum(weights.get(n, 0.0) for n in SLEEVE_NAMES),
        "SGOV": weights.get("SGOV", 0.0),
    }


def glide_weights_at(fraction: float, cfg: dict | None = None) -> dict:
    """Name-level weights at glide fraction a in [0, 1] (linear between base and end mix).
    Growth names keep their PRD §2 proportions (scaled pro-rata)."""
    cfg = get_cfg(cfg)
    if not -1e-12 <= fraction <= 1 + 1e-12:
        raise ValueError(f"glide fraction must be in [0, 1], got {fraction}")
    a = min(1.0, max(0.0, fraction))
    base = dict(cfg["base_targets"])
    bs = sleeves_of(base)
    end = cfg["t6_end_mix"]
    tgt = {k: (1 - a) * bs[k] + a * end[k] for k in bs}
    out = {"SPMO": tgt["SPMO"], "QUAL": tgt["QUAL"], "SGOV": tgt["SGOV"]}
    g_scale = tgt["GROWTH"] / bs["GROWTH"] if bs["GROWTH"] > 0 else 0.0
    for nme in SLEEVE_NAMES:
        if nme in base:
            out[nme] = base[nme] * g_scale
    return out


def glide_weights(step: int, cfg: dict | None = None) -> dict:
    """Weights at quarterly step `step` of glide_total_steps(cfg) (= step / N). This is the
    quarterly_steps helper; in research_monthly use glide_weights_at(glide_fraction(...)["fraction"])."""
    n = glide_total_steps(cfg)
    return glide_weights_at(max(0, min(n, step)) / n, cfg)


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
    mode_g = glide_mode(cfg)
    total = glide_total_steps(cfg)
    if states.t6_step is not None and states.t6_fraction is not None:
        raise ValueError("give t6_step or t6_fraction, not both")
    if states.t6_step is not None:
        if mode_g == "research_monthly":
            raise ValueError("t6_step is a quarterly_steps input; with glide_mode 'research_monthly' "
                             "pass t6_fraction (0..1) or leave both None to use the dates")
        step = states.t6_step
        if not 0 <= step <= total:
            raise ValueError(f"t6_step must be in [0, {total}], got {step}")
        glide = {"mode": mode_g, "quarter": step, "of": total, "fraction": step / total,
                 "m": None, "evaluated_month": None, "source": "explicit t6_step"}
    elif states.t6_fraction is not None:
        if not 0 <= states.t6_fraction <= 1:
            raise ValueError(f"t6_fraction must be in [0, 1], got {states.t6_fraction}")
        glide = {"mode": mode_g, "quarter": glide_step(states.trade_date, cfg), "of": total,
                 "fraction": float(states.t6_fraction), "m": None, "evaluated_month": None,
                 "source": "explicit t6_fraction"}
    else:
        glide = dict(glide_fraction(states.asof_date, states.trade_date, cfg), source="dates")
    a = glide["fraction"]

    # 1. T6 glide / base
    w = glide_weights_at(a, cfg)
    if glide["quarter"] == 0 and a == 0:
        steps.append(Step("BASE", "PRD §2 targets 35/40/20/5 (glide not started)", dict(w)))
    else:
        s = sleeves_of(w)
        where = (f"research a = (m - 33)/27 at m = {glide['m']} ({glide['evaluated_month']} close)"
                 if glide["m"] is not None else f"{glide['mode']}")
        steps.append(Step("T6", f"glide quarter {glide['quarter']} of {total}, fraction {a:.4f} ({where}) toward 10/50/5/35: "
                          f"SPMO {s['SPMO']:.2%} / QUAL {s['QUAL']:.2%} / growth {s['GROWTH']:.2%} / SGOV {s['SGOV']:.2%}", dict(w)))
        if glide["quarter"] == total and a < 1 - 1e-12:
            notes.append(f"T6: final glide quarter but fraction {a:.4f} < 1 (research glide reaches 1.0 only at "
                         f"m = 60, Jan 2033 close); end mix 10/50/5/35 not fully reached")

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
                        mv_tilt=mv, checks=check_weights(w, cfg), notes=notes, glide=glide)
