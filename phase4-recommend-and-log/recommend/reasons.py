"""Plain-English text: per-trigger summaries, per-trade reasons, and the not-fired summary.

Observed values follow the Phase 2 convention (trigger_engine/rules.py): returns,
drawdowns and changes are FRACTIONS (0.10 = 10%), except ROE change in points.
"""

from __future__ import annotations

from typing import Any

from .contract import (
    IPS_TARGETS, NOT_FIRED_STATUSES, STATUS_NOT_SCHEDULED, STATUS_PENDING_REVIEW,
    STATUS_RELEASED, STATUS_SKIPPED, STATUS_WATCH, TRIGGER_PRIORITY, RunInput, TriggerResult,
)

PP = 100.0  # fraction -> percentage points


def _num(v: Any) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v)


def _fpct(v: Any, dp: int = 1, sign: bool = True) -> str:
    """Fraction -> percent text."""
    return f"{float(v) * 100:{'+' if sign else ''}.{dp}f}%"


def _strip_tid(t: TriggerResult, text: str) -> str:
    for pre in (f"{t.id} skipped: ", f"{t.id} not checked: ", f"{t.id} not started: ", f"{t.id} not fired: ",
                f"{t.id} not flagged: ", f"{t.id}: ", f"{t.id} "):
        if text.startswith(pre):
            return text[len(pre):].rstrip(".")
    return text.rstrip(".")


def first(o: dict, *keys: str) -> Any:
    """First present, non-None value among keys (Phase 2 renamed some keys to DATA_FORMATS v1.1)."""
    for k in keys:
        if o.get(k) is not None:
            return o[k]
    return None


T1_DD = ("t1_sp500_dd", "drawdown")
T1_ABOVE = ("above_sma10", "above_ma10")
T4_Z = ("t4_relpb_z", "zscore")


END_MIX = "SPMO 10 / QUAL 50 / SGOV 35 / growth 5"


def _fraction_label(f: float) -> str:
    """'7.4%' plus an exact small fraction when there is one, e.g. '7.4% (2/27)'."""
    from fractions import Fraction
    pct = f"{f * PP:.1f}%"
    if 1e-9 < f < 1 - 1e-9:
        fr = Fraction(f).limit_denominator(60)
        if fr.denominator > 1 and abs(float(fr) - f) < 1e-9 and fr.denominator not in (10, 20):
            pct += f" ({fr.numerator}/{fr.denominator})"
    return pct


def glide_text(gs: dict | None, step: Any = None, steps: Any = None) -> str:
    """Plain-English T6 position. Uses Phase 3's glide_step.fraction (the share of the move from
    the starting IPS mix to the end mix actually applied); falls back to the calendar quarter
    when no fraction is given (e.g. 'quarter 2 of 10'), and never calls that quarter a step."""
    gs = gs or {}
    q, n = gs.get("quarter", step), gs.get("of", steps)
    when = f"quarter {q} of {n} of the glide period" if q is not None and n else ""
    f = gs.get("fraction")
    try:
        f = None if f is None else float(f)
    except (TypeError, ValueError):
        f = None
    if f is None:
        s = "glide toward " + END_MIX
        if when:
            s += f" ({when}; Phase 3 gave no glide fraction)"
        return s
    if f >= 1 - 1e-9:
        s = f"glide complete: at the {END_MIX} end mix"
    elif f <= 1e-9:
        s = f"glide not yet moved: still at the starting IPS mix ({END_MIX} is the end mix)"
    else:
        s = f"glide {_fraction_label(f)} of the way from the starting IPS mix to {END_MIX}"
    extra = []
    if gs.get("evaluated_month"):
        y, m = str(gs["evaluated_month"]).split("-")[:2]
        mon = ("January February March April May June July August September October November "
               "December").split()[int(m) - 1]
        extra.append(f"research schedule as of {mon} {y}")
    if when:
        extra.append(when)
    if extra:
        s += " (" + "; ".join(extra) + ")"
    if q is not None and n and q == n and f < 1 - 1e-9:
        s += "; the full end mix arrives with the next quarter-end trade"
    return s


def _template(t: TriggerResult) -> str | None:
    o = t.observed
    if not o and not (t.id == "T6" and t.glide):
        return None
    if t.id == "T1" and first(o, *T1_DD) is not None:
        s = f"S&P {_fpct(-abs(float(first(o, *T1_DD))))} from 52-wk high"
        above = first(o, *T1_ABOVE)
        if above is not None:
            s += ", above 10-mo MA" if above else ", below 10-mo MA"
        stage = o.get("stage_after")
        if stage and stage != "normal":
            s += f"; {stage}"
            if o.get("sgov_level"):
                s += f" (SGOV {_fpct(o['sgov_level'], 0, False)})"
        elif t.status == STATUS_RELEASED:
            s += "; redeploy SGOV to target"
        return s
    if t.id == "T2" and "months_trailing" in o:
        tot = o.get("total_difference")
        tot_s = f", {_fpct(tot, 2)} total" if tot is not None else ""
        if t.status in ("fired", "active"):
            s = f"SPMO trailed S&P {o['months_trailing']} months{tot_s}"
            if o.get("end_month"):
                s += f"; shift ends {o['end_month']}"
            return s
        if t.status == STATUS_RELEASED:
            return "6-month SPMO->QUAL shift ended; back to target"
        return f"SPMO trailed in {o['months_trailing']} of last {o.get('window_months', 3)} months{tot_s}"
    if t.id == "T2" and o.get("end_month") and t.status == "active":
        return f"10-pt SPMO->QUAL shift held until {o['end_month']}"
    if t.id == "T3" and "names" in o:
        names = o["names"] or {}
        if not names:
            return "no new fundamentals"
        parts = [f"{n} {d.get('failed', d.get('fails', '?'))}/3 fail" for n, d in names.items()]
        s = ", ".join(parts)
        if o.get("pending_review"):
            s += f"; awaiting review: {', '.join(o['pending_review'])}"
        if o.get("active_cuts"):
            s += f"; cutting {', '.join(o['active_cuts'])}"
        return s
    if t.id == "T4" and first(o, *T4_Z) is not None:
        s = f"z = {float(first(o, *T4_Z)):.2f}"
        rise = first(o, "rise_12m_pct", "rise_12m")
        if rise is not None:
            s += f", rel. P/B {_fpct(rise)} in 12 mo"
        return s
    if t.id == "T5":
        if "transfer" in o and o.get("transfer"):
            return f"Section A ${float(o['section_a_value']):,.0f} vs ${float(o['reserve']):,.0f} reserve; " \
                   f"transfer ${float(o['transfer']):,.0f}"
        if "funded_ratio" in o:
            s = f"A at {_fpct(o['funded_ratio'], 1, False)} of 7% path"
            if o.get("projected_gap"):
                s += f", projected gap ${float(o['projected_gap']):,.0f}"
            return ("watch: " + s) if t.status == STATUS_WATCH else s
        if "shortfall" in o:
            return f"Section A meets the ${float(o.get('reserve', 0)):,.0f} reserve"
    if t.id == "T6" and "step" in o:
        if t.status == STATUS_NOT_SCHEDULED:
            return None
        return glide_text(t.glide, o.get("step"), o.get("steps"))
    if t.id == "T6" and t.glide and t.status != STATUS_NOT_SCHEDULED:
        return glide_text(t.glide)
    return None


def t3_name_text(t: TriggerResult, ticker: str) -> str | None:
    """Per-name T3 text, e.g. 'NWSA failed 2 of 3 (EPS -50.2%, ROE -6.7 pts)'."""
    d = (t.observed.get("names") or {}).get(ticker)
    if not isinstance(d, dict):
        return None
    bits = []
    if d.get("eps_change") is not None:
        bits.append(f"EPS {_fpct(d['eps_change'])}")
    if d.get("roe_change_points") is not None:
        bits.append(f"ROE {float(d['roe_change_points']):+.1f} pts")
    if d.get("debt_ebitda_change") is not None:
        bits.append(f"Debt/EBITDA {float(d['debt_ebitda_change']):+.2f}x")
    s = f"{ticker} failed {d.get('failed', d.get('fails', '?'))} of 3"
    return s + (f" ({', '.join(bits)})" if bits else "")


def trigger_summary(t: TriggerResult) -> str:
    """Short text naming the trigger's input values."""
    if t.summary:
        return t.summary
    if t.status == STATUS_SKIPPED:
        return f"skipped: {t.skip_reason}"
    try:
        s = _template(t)
    except (TypeError, ValueError, KeyError):
        s = None
    if s:
        return s
    if t.detail:
        return _strip_tid(t, t.detail)
    if t.observed:
        return ", ".join(f"{k} = {_num(v)}" for k, v in t.observed.items() if not isinstance(v, (dict, list)))
    return "no values reported"


def fmt_w(a: float, b: float | None = None):
    """Format weight(s) as percent; use 2 decimals when 1 decimal would hide the difference."""
    if b is None:
        return f"{a * PP:.1f}%"
    dp = 1 if abs(a - b) * PP >= 0.1 or abs(a - b) < 1e-9 else 2
    return f"{a * PP:.{dp}f}%", f"{b * PP:.{dp}f}%"


def trade_reason(run: RunInput, ticker: str, current_w: float, target_w: float) -> tuple[str, list[str]]:
    """Return (reason text, driver ids) for one ticker's trade.

    Decomposes target - current into the pieces that caused it, biggest first:
    each Phase 3 trigger adjustment, the T6 glide position, the T5 transfer, a
    released trigger (e.g. T1 redeploy), and plain drift back to target.
    """
    tg = run.targets
    rank = {t: i for i, t in enumerate(TRIGGER_PRIORITY)}
    parts: list[tuple[float, int, str, str]] = []   # (|pp|, priority, driver, text)
    released = run.released
    if released:
        rebalance_label = "; ".join(f"{t.id} released ({trigger_summary(t)})" for t in released)
        rebalance_driver = ",".join(t.id for t in released)
    else:
        rebalance_label = "Quarterly rebalance" if run.run_type == "quarterly" else "Rebalance"
        rebalance_driver = "rebalance"

    if tg.transfer_to_section_a > 0 and ticker == "SGOV":
        parts.append((1e9, 0, "T5", f"T5: Jan 2033 transfer ${tg.transfer_to_section_a:,.2f} to Section A; "
                                    f"the remaining ${run.holdings.market_value - tg.transfer_to_section_a:,.2f} "
                                    f"is set to Phase 3's post-transfer targets"))

    adjs = [a for a in tg.adjustments if a.ticker == ticker and abs(a.delta) > 1e-9]
    for a in adjs:
        trig = run.trigger(a.trigger)
        summ = (t3_name_text(trig, ticker) if a.trigger == "T3" else None) or trigger_summary(trig)
        txt = f"{a.trigger}: {summ} ({a.delta * PP:+.1f} pp)"
        if a.note:
            txt += f" - {a.note}"
        parts.append((abs(a.delta) * PP, rank.get(a.trigger, 99), a.trigger, txt))

    if tg.base_weights is not None:
        base_w = tg.base_weights.get(ticker, 0.0)
        ips_w = IPS_TARGETS.get(ticker, 0.0)
        if tg.base == "glide":
            gs = tg.glide_step or {}
            step = base_w - current_w
            if abs(step) > 1e-6 or abs(base_w - ips_w) > 1e-6:
                cur, b = fmt_w(current_w, base_w)
                parts.append((abs(step) * PP, rank["T6"], "T6",
                              f"T6 sets base {b} (IPS {fmt_w(ips_w)}; now {cur}): {glide_text(gs)}"))
        elif abs(current_w - base_w) > 1e-6:
            cur, b = fmt_w(current_w, base_w)
            parts.append((abs(current_w - base_w) * PP, 50, rebalance_driver,
                          f"{rebalance_label}: {cur} now vs {b} target"))
    elif not adjs:
        driving = run.driving
        if driving:
            parts.append((0.0, 0, ",".join(t.id for t in driving),
                          "Target set by " + "; ".join(f"{t.id}: {trigger_summary(t)}" for t in driving)))
        else:
            cur, tgt = fmt_w(current_w, target_w)
            parts.append((0.0, 50, rebalance_driver, f"{rebalance_label}: {cur} now vs {tgt} target"))

    if not parts:
        cur, tgt = fmt_w(current_w, target_w)
        parts.append((0.0, 50, rebalance_driver, f"{rebalance_label}: {cur} -> {tgt} target"))

    parts.sort(key=lambda p: (-p[0], p[1]))
    drivers: list[str] = []
    for p in parts:
        for d in p[2].split(","):
            if d not in drivers:
                drivers.append(d)
    return " | ".join(p[3] for p in parts), drivers


def not_fired(run: RunInput) -> list[TriggerResult]:
    return [t for t in run.triggers if t.status in NOT_FIRED_STATUSES]


def not_fired_line(run: RunInput) -> str:
    """One-line summary in the PRD Section 7 style."""
    groups = {s: [t for t in run.triggers if t.status == s] for s in NOT_FIRED_STATUSES}
    plain = groups["not_fired"] + groups[STATUS_WATCH] + groups[STATUS_NOT_SCHEDULED]
    order = {t: i for i, t in enumerate(("T1", "T2", "T3", "T4", "T5", "T6"))}
    plain.sort(key=lambda t: order[t.id])

    def lab(t: TriggerResult) -> str:
        s = trigger_summary(t)
        if t.status == STATUS_NOT_SCHEDULED and not s.startswith("not "):
            s = f"not scheduled: {s}"
        return f"{t.id} ({s})"

    line = "Not fired: " + (", ".join(lab(t) for t in plain) or "none")
    if groups[STATUS_PENDING_REVIEW]:
        line += "  |  Awaiting human review: " + ", ".join(
            f"{t.id} ({trigger_summary(t)})" for t in groups[STATUS_PENDING_REVIEW])
    if groups[STATUS_SKIPPED]:
        line += "  |  Skipped (data missing/stale): " + ", ".join(
            f"{t.id} ({t.skip_reason})" for t in groups[STATUS_SKIPPED])
    return line


def observed_text(t: TriggerResult) -> str:
    if t.status == STATUS_SKIPPED and not t.observed:
        return f"n/a - {t.skip_reason}"
    if not t.observed:
        return "n/a"
    out = []
    for k, v in t.observed.items():
        if isinstance(v, dict):
            v = "; ".join(f"{kk}: {vv}" for kk, vv in v.items())
        elif isinstance(v, list):
            v = ", ".join(_num(x) for x in v) or "[]"
        out.append(f"{k} = {_num(v)}")
    return ", ".join(out)
