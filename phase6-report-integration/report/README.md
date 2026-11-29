# Phase 6: report integration (Section B rebalancing checker)

- Generator: `tools/generate_report.py` (one command, see `RUNBOOK.md`)
- Input contract for Phase 4 / Phase 5: `INPUT_SCHEMA.md`
- One-page trigger summary: `summary/trigger_summary.md` (+ `.html`)
- Limits section: `summary/limits.md` (+ `.html`)
- Charts: `charts/growth.png`, `charts/drawdown.png`, `charts/sgov_weight.png`
- Tables: `exports/` (CSV, Markdown, HTML) and `exports/report_tables.xlsx`

The report **leads with January 1996–September 2026**. Full-history (1965-07..2026-09) and real-ETF
(2015-11..2026-09) charts are written under `charts/appendix_*` as secondary views (**Research engine, reference window, not checker-validated**; the 1996–now lead is the checker-validated part); regenerate either
as the lead with `--start/--end`.

Current state: generated from the research backtest only. Headline metrics are computed by running the
research engine on 1996-01..2026-09 (never typed in). The decision log is **derived from the research
engine's trigger state changes** (optimized set, 1996–2026), not the Phase 4 checker log; approval fields are placeholders.
The Trigger 5 Monte Carlo is left unchanged (cautious-case 88.7% vs the 95% target).
