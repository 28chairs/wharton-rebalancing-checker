"""Readable one-run report: Section 7 text block and a fuller Markdown version."""

from __future__ import annotations

from .contract import STATUS_SKIPPED, RunInput
from .reasons import not_fired, not_fired_line, observed_text, trigger_summary
from .trades import TradePlan

PP = 100.0


def _money(v: float) -> str:
    return f"${v:,.2f}"


def _shares(v: float) -> str:
    return f"{int(v):,}" if float(v).is_integer() else f"{v:,.4f}"


def fired_ids(run: RunInput) -> str:
    ids = [t.id for t in run.driving]
    return ", ".join(ids) if ids else "none"


def render_text(run: RunInput, plan: TradePlan) -> str:
    """Fixed-width block in the PRD Section 7 format."""
    lines = [f"Run: {run.run_date.isoformat()}  |  Section B value: {_money(plan.section_b_value)}"
             f"  |  Triggers fired: {fired_ids(run)}"]
    lines.append(f"{'Trade':<24} {'From -> To weight':<20} {'Shares':>8} {'Amount':>14}    Reason")
    if plan.transfer_to_section_a:
        lines.append(f"{'Transfer B -> A':<24} {'':<20} {'':>8} {_money(plan.transfer_to_section_a):>14}    "
                     f"T5: Jan 2033 one-time transfer, SGOV first")
    for t in plan.trades:
        label = f"{'Buy' if t.side == 'BUY' else 'Sell'} {t.ticker}"
        wts = f"{t.from_weight * PP:.1f}% -> {t.to_weight * PP:.1f}%"
        lines.append(f"{label:<24} {wts:<20} {_shares(t.shares):>8} {_money(t.amount):>14}    {t.reason}")
    if not plan.trades:
        lines.append(plan.no_trade_reason or "No trades: holdings already at target after share rounding.")
    lines.append(f"Residual cash: {_money(plan.residual_cash)} ({plan.residual_cash_weight * PP:.2f}%)")
    lines.append(not_fired_line(run))
    return "\n".join(lines)


def render_markdown(run: RunInput, plan: TradePlan, run_id: str = "", status: str = "PENDING") -> str:
    md: list[str] = []
    md.append(f"# Section B rebalancing check: {run.run_date.isoformat()}")
    md.append("")
    md.append(f"**Run:** {run.run_date.isoformat()}  |  **Section B value:** {_money(plan.section_b_value)}"
              f"  |  **Triggers fired:** {fired_ids(run)}")
    md.append("")
    meta = [f"Run type: {run.run_type}", f"Data timestamp: {run.data_timestamp}"]
    if run_id:
        meta.append(f"Run ID: `{run_id}`")
    md.append(" · ".join(meta))
    md.append("")
    md.append(f"> **Status: {status}.** The checker recommends; a person approves. "
              "Nothing here has been executed.")
    md.append("")

    md.append("## Recommended trades")
    md.append("")
    if plan.trades:
        md.append("| Trade | From -> To weight | Shares | Price | Amount | Reason |")
        md.append("|---|---|---:|---:|---:|---|")
        for t in plan.trades:
            label = f"{'Buy' if t.side == 'BUY' else 'Sell'} {t.ticker}"
            md.append(f"| {label} | {t.from_weight * PP:.1f}% -> {t.to_weight * PP:.1f}% | "
                      f"{_shares(t.shares)} | {_money(t.price)} | {_money(t.amount)} | "
                      f"{t.reason.replace('|', '/')} |")
        md.append("")
        md.append(f"Sells {_money(plan.total_sells)} · Buys {_money(plan.total_buys)} · "
                  f"Cash before {_money(plan.cash_before)} · **Residual cash {_money(plan.residual_cash)}** "
                  f"({plan.residual_cash_weight * PP:.2f}% of Section B, from whole-share rounding)")
    else:
        md.append(plan.no_trade_reason or "No trades: holdings already at target after share rounding.")
    if plan.transfer_to_section_a:
        md.append("")
        md.append(f"**T5 transfer to Section A:** {_money(plan.transfer_to_section_a)} "
                  "(January 2033 only; one-time transfer between separate books, SGOV first). "
                  "Target weights above apply to the remaining Section B value of "
                  f"{_money(plan.investable_value)}.")
    if plan.skipped_small:
        md.append("")
        md.append(f"Skipped as below the minimum trade size: {', '.join(plan.skipped_small)}.")
    md.append("")

    tg = run.targets
    if tg.base == "glide" and tg.glide_step:
        md.append("## Glide step")
        md.append("")
        md.append(f"T6: quarter {tg.glide_step.get('quarter')} of {tg.glide_step.get('of', 9)} toward "
                  "SPMO 10 / QUAL 50 / growth 5 / SGOV 35 by January 2033.")
        md.append("")

    md.append("## Triggers")
    md.append("")
    md.append("| Trigger | Status | Condition checked | Observed values |")
    md.append("|---|---|---|---|")
    for t in run.triggers:
        md.append(f"| {t.id} {t.name} | {t.status.replace('_', ' ')} | {t.condition} | "
                  f"{observed_text(t).replace('|', '/')} |")
    md.append("")
    md.append("## Not fired")
    md.append("")
    md.append(not_fired_line(run))
    md.append("")
    for t in not_fired(run):
        tag = "skipped" if t.status == STATUS_SKIPPED else "not fired"
        md.append(f"- **{t.id} {t.name}** ({tag}): checked *{t.condition}*; observed {trigger_summary(t)}.")
    md.append("")

    notes: list[str] = []
    if "t2_mv_tilt_pp" in tg.notes:
        notes.append(f"T2 mean-variance tilt (logged, not used): {float(tg.notes['t2_mv_tilt_pp']):+.1f} pp "
                     "SPMO->QUAL, capped at 10 pp; the fixed 10 pp shift is the default.")
    if any("T3" in t.drivers for t in plan.trades):
        notes.append("T3 trades need a human check that the failures aren't one-time items "
                     "(write-down, acquisition) before approval.")
    for k, v in tg.notes.items():
        if k != "t2_mv_tilt_pp":
            notes.append(f"{k}: {v}")
    if notes:
        md.append("## Notes")
        md.append("")
        md.extend(f"- {n}" for n in notes)
        md.append("")

    md.append("## Section 7 block")
    md.append("")
    md.append("```")
    md.append(render_text(run, plan))
    md.append("```")
    md.append("")
    md.append("## Approval")
    md.append("")
    rid = run_id or "<run_id>"
    md.append(f"- [ ] Approved by ____ on ____  ->  `python -m recommend approve {rid} --approver \"NAME\"`")
    md.append(f"- [ ] Executed by ____ on ____  ->  `python -m recommend execute {rid} --by \"NAME\"` "
              "(refused unless approved)")
    md.append("")
    return "\n".join(md)
