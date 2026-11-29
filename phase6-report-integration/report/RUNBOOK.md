# Rerun run-book: refresh every report number before submission

Python: `/workspace/venv/bin/python` (pandas, numpy, matplotlib, openpyxl). Runtime about 2 seconds.

## 0. Today (no Phase 4/5 output yet): research-only run
```
cd /workspace/wharton/report
/workspace/venv/bin/python tools/generate_report.py
```
Everything is filled from `/workspace/wharton/backtest/`; Phase 4/5 columns show `[PENDING PHASE 4]` / `[PENDING PHASE 5]`.
The lead window is **January 1996–September 2026** (`--start` / `--end` default to `1996-01` and `2026-09`).
Headline CAGR, vol, Sharpe and max drawdown are computed by running the research engine on that window.
Appendix charts for 1965-07..2026-09 and 2015-11..2026-09 are written under `charts/appendix_*` unless you pass `--no-appendix`.
Do not re-run or edit `mc_t5.py` / `results_t5_mc.csv`: the Trigger 5 simulation is kept as is (cautious-case 88.7% vs the 95% target).

## 1. Refresh research data (optional; Phase 5 replaces this step)
Only if the research fallback itself should be refreshed. Note: re-fetching changes the data window (`yf_close.csv`) and every downstream number.
```
cd /workspace/wharton/data && /workspace/venv/bin/python fetch.py          # -> yf_close.csv
cd /workspace/wharton/backtest
/workspace/venv/bin/python results1.py   # -> results_main.csv, results_episodes.csv
/workspace/venv/bin/python results2.py   # -> results_glide.csv
/workspace/venv/bin/python results3.py   # -> results_etf_era.csv
/workspace/venv/bin/python mc_t5.py      # -> results_t5_mc.csv
/workspace/venv/bin/python sweep.py && /workspace/venv/bin/python sweep2.py   # -> sweep_results.csv, sweep_t1def.csv
/workspace/venv/bin/python t3snap2.py    # -> t3_snapshot.csv
```
(These research scripts were not re-run or modified by Phase 6; check their runtime before relying on this.)

## 1b. Refresh Phase 1 signals (feeds the latest T1/T2/T4 readings and the T2 hit rate)
```
cd /workspace/wharton/checker && /workspace/venv/bin/python -m checker.pipeline
```
This rewrites `checker/store/signals_monthly.csv`, `signals_latest.json` and `snapshots/latest/monthly.csv` (see `checker/DATA_FORMATS.md`).
Use `--signals-dir DIR` / `--checker-monthly FILE` on the report command to point at a specific snapshot instead.

## 2. Produce fresh Phase 4 and Phase 5 output
Have Phase 4 write `decision_log.csv` and Phase 5 write the files listed in `INPUT_SCHEMA.md`, e.g. to
`/workspace/wharton/phase4_out/` and `/workspace/wharton/phase5_out/` (any folder name except dist/build/out/coverage/target).

## 3. Regenerate the report from them (final run uses --strict)
```
cd /workspace/wharton/report
/workspace/venv/bin/python tools/generate_report.py \
  --phase4 /workspace/wharton/phase4_out \
  --phase5 /workspace/wharton/phase5_out \
  --strict
```
`--strict` stops with an error if any input would fall back to research data. That includes the Phase 1 signals file. A missing required
column stops with `[schema] ... missing required columns`.

## 4. Check before pasting into the report
1. Console JSON: `metrics`, `timeseries`, `decision_log` should all say `phase5` / `phase4`;
   `consistency_all_match` must be `true` (time series reproduce the metrics table's headline 1996–now CAGR and max DD within 0.1 pt).
1b. `exports/provenance.csv`: rows `signals`, `signals_latest`, `spmo_qual_monthly_returns` should say `phase1`, with today's timestamp.
2. `grep -c "PENDING PHASE" summary/trigger_summary.md` → should be 0 for the final submission.
3. Open `charts/*.png`, `summary/trigger_summary.html`, `summary/limits.html`, `exports/report_tables.xlsx`.
4. `exports/provenance.csv` lists the exact file and timestamp behind every number: cite it in the appendix.
5. Re-read `summary/limits.md`: its static wording (proxies, 2025 tariff example) should still be true for the new data.

## Outputs (all overwritten on every run)
- `exports/`: decision_log, metrics (formatted) + metrics_raw, episodes (+ formatted), timeseries, consistency_check, validation (if given), provenance, trigger_summary.csv, each as CSV + Markdown + HTML; plus `report_tables.xlsx` with one sheet per table.
- `charts/`: growth.png, drawdown.png, sgov_weight.png
- `summary/`: trigger_summary.md/.html (one page), limits.md/.html

Other options: `--out DIR` (write elsewhere), `--start/--end YYYY-MM` (window for the research-engine time series, derived log, and lead charts; defaults are 1996-01 and 2026-09). Examples: `--start 1965-07 --end 2026-09` for the full-history reference, or `--start 2015-11 --end 2026-09` for the real-ETF window. `--no-appendix` skips the secondary chart folders.
