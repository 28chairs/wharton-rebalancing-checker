"""Readable one-run report: Section 7 text block and a fuller Markdown version."""

from __future__ import annotations

from .contract import RunInput
from .reasons import fmt_w, glide_text, not_fired, not_fired_line, observed_text, trigger_summary
from .trades import TradePlan

PP = 100.0


def _money(v: float) -> str:
    return f"${v:,.2f}"


def _shares(v: float) -> str:
    return f"{int(v):,}" if float(v).is_integer() else f"{v:,.4f}"


def fired_ids(run: RunInput) -> str:
    ids = [t.id if t.status == "fired" else f"{t.id} ({t.status})" for t in run.driving]
    ids += [f"{t.id} (released)" for t in run.released if t not in run.driving]
    return ", ".join(ids) if ids else "none"


_KIND_TAG = {"sweep": " (cash sweep)", "rebalance+sweep": " (net, incl. sweep)",
            "t5_funding": " (T5 funding)", "t5_funding+sweep": " (T5 funding, net of sweep)"}

_T5_MODE_TEXT = {
    "proportional_overweight": "raised by selling every overweight holding in proportion to its overweight "
                               "(Claire-approved deviation from PRD §T5); no buys this run",
    "sgov_first": "raised SGOV first, then the most overweight, then pro-rata (sgov_first setting); no buys this run",
    "full_rebalance": "rest rebalanced to Phase 3 post-transfer targets (full_rebalance setting)",
}


def target_notes(n: dict) -> list[str]:
    """Readable lines from Phase 3's notes (plain strings, or its structured fields)."""
    out: list[str] = []
    if "t2_mv_tilt_pp" in n:
        out.append(f"T2 mean-variance tilt (logged, not used): {float(n['t2_mv_tilt_pp']):.1f} pp "
                   "SPMO->QUAL (Phase 3 caps it at 0-10 pp); the fixed 10 pp SPMO->QUAL shift is the default.")
    elif isinstance(n.get("t2_mv_tilt"), dict):
        out.append(f"T2 mean-variance tilt status: {n['t2_mv_tilt'].get('status')} (logged, not used).")
    chk = n.get("checks")
    if isinstance(chk, dict) and not chk.get("ok", True):
        out.append("WEIGHT CHECK VIOLATIONS from Phase 3: " + "; ".join(map(str, chk.get("violations", []))))
    tr = n.get("t5_transfer")
    if isinstance(tr, dict):
        out.append(f"T5 transfer plan (Phase 3): ${float(tr.get('transfer', 0)):,.2f} (shortfall "
                   f"${float(tr.get('shortfall', 0)):,.2f}; fully funded: {tr.get('fully_funded')}). Which "
                   "holdings are sold is set by Phase 4's t5_funding setting (see the trades), not by "
                   "Phase 3's SGOV-first sales list.")
    elif tr:
        out.append(f"T5 transfer: {tr}")
    extra = n.get("notes")
    if isinstance(extra, list):
        out.extend(str(x) for x in extra)
    for k, v in n.items():
        if k not in ("t2_mv_tilt_pp", "t2_mv_tilt", "checks", "t5_transfer", "notes"):
            out.append(f"{k}: {v}")
    return out


def render_text(run: RunInput, plan: TradePlan) -> str:
    """Fixed-width block in the PRD Section 7 format."""
    lines = [f"Run: {run.run_date.isoformat()} (data as of {run.asof_date})  |  Section B value: "
             f"{_money(plan.section_b_value)}  |  Triggers fired: {fired_ids(run)}"]
    lines.append(f"{'Trade':<28} {'From -> To weight':<20} {'Shares':>8} {'Amount':>14}    Reason")
    if plan.transfer_to_section_a:
        lines.append(f"{'Transfer B -> A':<28} {'':<20} {'':>8} {_money(plan.transfer_to_section_a):>14}    "
                     f"T5: Jan 2033 one-time transfer; {_T5_MODE_TEXT.get(plan.t5_funding, '')}")
    for t in plan.trades:
        label = f"{'Buy' if t.side == 'BUY' else 'Sell'} {t.ticker}" + _KIND_TAG.get(t.kind, "")
        wts = "%s -> %s" % fmt_w(t.from_weight, t.to_weight)
        lines.append(f"{label:<28} {wts:<20} {_shares(t.shares):>8} {_money(t.amount):>14}    {t.reason}")
    if not plan.trades:
        lines.append(plan.no_trade_reason or "No trades: holdings already at target after share rounding.")
    if plan.transfer_to_section_a:
        lines.append(f"(Weights are % of the post-transfer Section B value {_money(plan.investable_value)})")
    lines.append(f"Residual cash: {_money(plan.residual_cash)} ({plan.residual_cash_weight * PP:.2f}%)")
    lines.append(not_fired_line(run))
    return "\n".join(lines)


def render_markdown(run: RunInput, plan: TradePlan, run_id: str = "", status: str = "PENDING") -> str:
    md: list[str] = []
    md.append(f"# Section B rebalancing check: {run.run_date.isoformat()}")
    md.append("")
    md.append(f"**Run:** {run.run_date.isoformat()}  |  **Data as of:** {run.asof_date}"
              f"{' (inferred)' if run.asof_inferred else ''}  |  **Section B value:** {_money(plan.section_b_value)}"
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
    if run.warnings:
        md.append("**Input warnings:**")
        md.extend(f"- {w}" for w in run.warnings)
        md.append("")

    md.append("## Recommended trades")
    md.append("")
    if plan.trades:
        md.append("| Trade | From -> To weight | Shares | Price | Amount | Reason |")
        md.append("|---|---|---:|---:|---:|---|")
        for t in plan.trades:
            label = f"{'Buy' if t.side == 'BUY' else 'Sell'} {t.ticker}" + _KIND_TAG.get(t.kind, "")
            md.append(f"| {label} | {'%s -> %s' % fmt_w(t.from_weight, t.to_weight)} | "
                      f"{_shares(t.shares)} | {_money(t.price)} | {_money(t.amount)} | "
                      f"{t.reason.replace('|', '/')} |")
        md.append("")
        md.append(f"Sells {_money(plan.total_sells)} · Buys {_money(plan.total_buys)} · "
                  f"Cash before {_money(plan.cash_before)} · **Residual cash {_money(plan.residual_cash)}** "
                  f"({plan.residual_cash_weight * PP:.2f}% of Section B)")
        sw = plan.sweep
        md.append("")
        if sw and sw.kind == "sweep":
            md.append(f"Cash sweep: {_money(plan.residual_before_sweep)} left after whole-share rounding; "
                      f"{_shares(sw.shares)} {sw.ticker} bought ({_money(sw.amount)}).")
        elif sw:
            md.append(f"Cash sweep: {_money(plan.residual_before_sweep)} left after whole-share rounding adds "
                      f"{_shares(plan.sweep_shares)} {sw.ticker}, netted into the one {sw.ticker} trade "
                      f"({sw.side.lower()} {_shares(sw.shares)}), so {sw.ticker} is never both sold and bought.")
        elif plan.t5_funding and plan.t5_funding != "full_rebalance":
            sw5 = next((t for t in plan.trades if t.kind == "t5_funding+sweep"), None)
            if sw5:
                md.append(f"Cash sweep: the sales raise {_money(plan.residual_before_sweep)} more than the transfer "
                          f"needs; {_shares(plan.sweep_shares)} fewer {sw5.ticker} are sold instead (no buys in "
                          f"the transfer run).")
            else:
                md.append(f"Cash sweep: none in the transfer run (it never buys); the {_money(plan.residual_cash)} "
                          f"raised over the transfer is whole-share rounding and stays as cash.")
        elif plan.sweep_note:
            md.append(f"Cash sweep: {plan.sweep_note}; the cash stays uninvested.")
        elif plan.sweep_to and plan.sweep_shares:
            md.append(f"Cash sweep: {_money(plan.residual_before_sweep)} left over exactly offsets the "
                      f"{plan.sweep_to} rebalance sale, so no {plan.sweep_to} trade is needed.")
        elif plan.sweep_to:
            md.append(f"Cash sweep into {plan.sweep_to}: none ({_money(plan.residual_before_sweep)} left over is "
                      f"below one share or the {_money(plan.min_trade_usd)} minimum).")
        if plan.forced_small:
            md.append(f"Kept although under the {_money(plan.min_trade_usd)} minimum, because the T5 transfer "
                      f"needs the cash: {', '.join(plan.forced_small)}.")
        md.append(f"Settings: {'fractional' if any(not float(t.shares).is_integer() for t in plan.trades) else 'whole'} "
                  f"shares · minimum trade {_money(plan.min_trade_usd)} · sweep to {plan.sweep_to or 'off'}"
                  + (f" · T5 funding {plan.t5_funding}." if plan.t5_funding else "."))
    else:
        md.append(plan.no_trade_reason or "No trades: holdings already at target after share rounding.")
    if plan.transfer_to_section_a:
        md.append("")
        md.append(f"**T5 transfer to Section A:** {_money(plan.transfer_to_section_a)} "
                  "(January 2033 only; one-time transfer between separate books). Weights are % of the "
                  f"remaining Section B value of {_money(plan.investable_value)} (Phase 3's post-transfer targets).")
        if plan.t5_funding == "proportional_overweight":
            md.append("")
            md.append("**Funding (`t5_funding = proportional_overweight`, Claire-approved deviation from PRD §T5):** "
                      "the cash needed is raised by selling every holding that is overweight against those targets, "
                      "each in proportion to its dollar overweight (whole shares, rounded so the sales cover the "
                      "transfer; sales under the minimum are re-spread). Underweight holdings are not bought in "
                      "this run; they wait for the next rebalance.")
        elif plan.t5_funding == "sgov_first":
            md.append("")
            md.append("**Funding (`t5_funding = sgov_first`):** SGOV is sold first, then the most overweight "
                      "holding, then pro-rata, as Phase 3's plan_transfer. The Claire-approved deviation from "
                      "PRD §T5 makes proportional_overweight the default. No buys in this run.")
        elif plan.t5_funding == "full_rebalance":
            md.append("")
            md.append("**Funding (`t5_funding = full_rebalance`):** the remaining value is rebalanced to Phase 3's "
                      "post-transfer targets, which can buy underweight holdings. The Claire-approved deviation "
                      "from PRD §T5 makes proportional_overweight the default.")
    if plan.skipped_small:
        md.append("")
        md.append(f"Skipped as below the {_money(plan.min_trade_usd)} minimum trade: "
                  f"{', '.join(plan.skipped_small)}.")
    md.append("")

    tg = run.targets
    if tg.base == "glide" and tg.glide_step:
        md.append("## Glide path")
        md.append("")
        md.append(f"T6: {glide_text(tg.glide_step)}. The starting IPS mix is SPMO 35 / QUAL 40 / "
                  "SGOV 5 / growth 20.")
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
        tag = t.status.replace("_", " ")
        md.append(f"- **{t.id} {t.name}** ({tag}): checked *{t.condition}*; observed {trigger_summary(t)}.")
    md.append("")

    notes = target_notes(tg.notes)
    if any("T3" in t.drivers for t in plan.trades):
        notes.append("T3 trades need a human check that the failures aren't one-time items "
                     "(write-down, acquisition) before approval.")
    if any(t.status == "pending_review" for t in run.triggers):
        notes.append("T3 flagged names are awaiting a person's one-time-item review; no T3 cut is in this "
                     "trade list until they're confirmed.")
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
