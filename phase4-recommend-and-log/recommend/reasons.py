"""Plain-English text: per-trigger summaries, per-trade reasons, and the not-fired summary."""

from __future__ import annotations

from typing import Any

from .contract import (
    IPS_TARGETS, STATUS_NOT_FIRED, STATUS_SKIPPED, TRIGGER_PRIORITY,
    RunInput, TriggerResult,
)

PP = 100.0  # fraction -> percentage points


def _fmt_num(v: Any) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def _pct(v: Any) -> str:
    """Observed percent values arrive in percent units (e.g. -4.1 means -4.1%)."""
    return f"{float(v):+.1f}%"


def trigger_summary(t: TriggerResult) -> str:
    """Short text naming the trigger's input values. Phase 2's own summary wins."""
    if t.summary:
        return t.summary
    if t.status == STATUS_SKIPPED:
        return f"skipped: {t.skip_reason}"
    o = t.observed
    try:
        if t.id == "T1" and "sp500_drawdown_pct" in o:
            s = f"S&P {_pct(o['sp500_drawdown_pct'])} from 52-wk high"
            if o.get("tier"):
                s += f", tier {o['tier']} (SGOV {o.get('sgov_level_pct', '?')}%)"
            if "above_10m_ma" in o:
                s += ", above 10-mo MA" if o["above_10m_ma"] else ", below 10-mo MA"
            return s
        if t.id == "T2" and "months_trailing" in o:
            s = f"SPMO trailed S&P {o['months_trailing']} months, {_pct(o.get('cum_shortfall_pct', 0))} total"
            if o.get("hold_ends"):
                s += f"; 6-month shift ends {o['hold_ends']}"
            return s
        if t.id == "T3" and "names" in o:
            parts = [f"{n} {d.get('fails', '?')}/3 fail" for n, d in o["names"].items()]
            return ", ".join(parts) if parts else "no 2-of-3 fails"
        if t.id == "T4" and "z" in o:
            s = f"z = {_fmt_num(float(o['z']))}"
            if "rel_pb_12m_change_pct" in o:
                s += f", rel. P/B {_pct(o['rel_pb_12m_change_pct'])} in 12 mo"
            return s
        if t.id == "T5" and "a_pct_of_path" in o:
            s = f"A at {_fmt_num(float(o['a_pct_of_path']))}% of path"
            if "projected_gap" in o:
                s += f", projected gap ${float(o['projected_gap']):,.0f}"
            return ("watch: " + s) if t.status == STATUS_NOT_FIRED else s
        if t.id == "T6" and "quarter" in o:
            return f"quarter {o['quarter']} of {o.get('of', 9)} toward 10/50/5/35"
    except (TypeError, ValueError):
        pass
    if o:
        return ", ".join(f"{k} = {_fmt_num(v)}" for k, v in o.items())
    if t.id == "T6" and t.status == STATUS_NOT_FIRED:
        return "before Q4 2030 start"
    return "no values reported"


def trade_reason(run: RunInput, ticker: str, current_w: float, target_w: float) -> tuple[str, list[str]]:
    """Return (reason text, driver trigger ids) for one ticker's trade.

    Decomposes target - current into: drift back to base (quarterly rebalance),
    the glide-path step (T6), and each trigger adjustment from Phase 3.
    """
    tg = run.targets
    order = {t: i for i, t in enumerate(TRIGGER_PRIORITY)}
    adjs = sorted((a for a in tg.adjustments if a.ticker == ticker and abs(a.delta) > 1e-9),
                  key=lambda a: order.get(a.trigger, 99))
    parts: list[str] = []
    drivers: list[str] = []

    if tg.transfer_to_section_a > 0 and ticker == "SGOV":
        drivers.append("T5")

    for a in adjs:
        t = run.trigger(a.trigger)
        txt = f"{a.trigger}: {trigger_summary(t)} ({a.delta * PP:+.1f} pp)"
        if a.note:
            txt += f" - {a.note}"
        parts.append(txt)
        if a.trigger not in drivers:
            drivers.append(a.trigger)

    if tg.base_weights is not None:
        base_w = tg.base_weights.get(ticker, 0.0)
        ips_w = IPS_TARGETS.get(ticker, 0.0)
        if tg.base == "glide" and abs(base_w - ips_w) > 1e-6:
            gs = tg.glide_step or {}
            q = f"quarter {gs.get('quarter', '?')} of {gs.get('of', 9)}"
            parts.append(f"T6: glide {q} toward 10/50/5/35 (base {ips_w * PP:.1f}% -> {base_w * PP:.1f}%)")
            if "T6" not in drivers:
                drivers.append("T6")
        if abs(current_w - base_w) > 5e-4:
            parts.insert(0, f"Quarterly rebalance: drifted to {current_w * PP:.1f}% vs {base_w * PP:.1f}% base target")
            drivers.insert(0, "rebalance")
    elif not adjs:
        driving = [t for t in run.driving]
        if driving:
            parts.append("Target set by " + "; ".join(f"{t.id}: {trigger_summary(t)}" for t in driving))
            drivers.extend(t.id for t in driving)
        else:
            parts.append(f"Quarterly rebalance: drifted to {current_w * PP:.1f}% vs {target_w * PP:.1f}% target")
            drivers.append("rebalance")

    if tg.transfer_to_section_a > 0 and ticker == "SGOV":
        parts.insert(0, f"T5: Jan 2033 transfer ${tg.transfer_to_section_a:,.2f} to Section A, funded from SGOV first")

    if not parts:
        parts.append(f"Rebalance to {target_w * PP:.1f}% target")
        drivers.append("rebalance")
    return " | ".join(parts), drivers


def not_fired(run: RunInput) -> list[TriggerResult]:
    return [t for t in run.triggers if t.status in (STATUS_NOT_FIRED, STATUS_SKIPPED)]


def not_fired_line(run: RunInput) -> str:
    """One-line summary in the PRD Section 7 style."""
    nf = [t for t in run.triggers if t.status == STATUS_NOT_FIRED]
    sk = [t for t in run.triggers if t.status == STATUS_SKIPPED]
    line = "Not fired: " + (", ".join(f"{t.id} ({trigger_summary(t)})" for t in nf) or "none")
    if sk:
        line += "  |  Skipped (data missing/stale): " + ", ".join(f"{t.id} ({t.skip_reason})" for t in sk)
    return line


def observed_text(t: TriggerResult) -> str:
    if t.status == STATUS_SKIPPED:
        return f"n/a - {t.skip_reason}"
    if not t.observed:
        return "n/a"
    out = []
    for k, v in t.observed.items():
        if isinstance(v, dict):
            v = "; ".join(f"{kk}: {vv}" for kk, vv in v.items())
        out.append(f"{k} = {_fmt_num(v)}")
    return ", ".join(out)
