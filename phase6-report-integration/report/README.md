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

Current state: **final strict run done Nov 29, 2026** (`--strict`, output in `/workspace/wharton/report-final/`). Inputs: Phase 1 signals
(`checker/store/`), the Phase 4 **historical replay (simulation)** (`checker/recommend/phase4-replay/`), and final Phase 5
(`phase5_out/`). Result: exit 0, 36/36 validation checks pass, 0 mismatches against the research-derived log. The appendix
charts (1965–2026, 2015–2026) are research-only by design (Research engine, reference window, not checker-validated); the
1996–now lead is the checker-validated part. The Trigger 5 Monte Carlo is unchanged (cautious-case 88.7% vs the 95% target).
To rerun, follow `RUNBOOK.md` §3.
