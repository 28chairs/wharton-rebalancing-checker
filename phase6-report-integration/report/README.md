# Phase 6: report integration (Section B rebalancing checker)

- Generator: `tools/generate_report.py` (one command, see `RUNBOOK.md`)
- Input contract for Phase 4 / Phase 5: `INPUT_SCHEMA.md`
- One-page trigger summary: `summary/trigger_summary.md` (+ `.html`)
- Limits section: `summary/limits.md` (+ `.html`)
- Charts: `charts/growth.png`, `charts/drawdown.png`, `charts/sgov_weight.png`
- Tables: `exports/` (CSV, Markdown, HTML) and `exports/report_tables.xlsx`

Current state: generated from the research backtest only. The decision log is **derived from the research
engine's trigger state changes** (optimized set, 1965–2026), not the Phase 4 checker log; approval fields are placeholders.
