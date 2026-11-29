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
Appendix charts for 1965-07..2026-09 and 2015-11..2026-09 are written under `charts/appendix_*` unless you pass `--no-appendix`. They are labelled **Research engine, reference window, not checker-validated**; the 1996–now lead is the checker-validated part.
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

## 1c. Refresh the Phase 4 decision log
```
cd /workspace/wharton/checker
/workspace/venv/bin/python -m recommend --log <log.jsonl> export-phase6 --out-dir /workspace/wharton/checker/recommend/phase4-export
```
- Use `/workspace/venv` (the wharton-checker venv lacks numpy/pandas).
- `--log recommend/examples/sample_decision_log.jsonl` rebuilds today's file: 8 **fixture** runs, all pending. The report labels it SAMPLE/FIXTURE automatically (run dates are in the future); add `--phase4-sample` to force the label.
- Without `--log` the export reads the live log, which is empty today: you get a **header-only** `decision_log.csv`, which means no live checker runs yet. The report then shows "no runs in Phase 4 log yet (header only)".
- The default export folder is `recommend/phase4-export/`; pass whatever folder Phase 4 uses to `--phase4`, nothing is hardcoded.

**Historical replay (the report's Phase 4 input):**
```
cd /workspace/wharton/checker
/workspace/venv/bin/python -m recommend replay --overwrite                              # rebuild replay log + recommend/phase4-replay/decision_log.csv
/workspace/venv/bin/python -m recommend export-replay --phase6-dir recommend/phase4-replay   # re-export only
```
Rows are `mode=replay`, `approval_status=replay-auto`, `executed=False`; the report labels them **historical replay (simulation)** automatically (do not pass `--phase4-sample`).
SGOV is netted to one trade per run (`trade_kind` = rebalance / rebalance+sweep / sweep / blank); the report counts rows and never sums by kind.

Interim run (Phase 5 still being re-run by Atlas, so no `--strict`):
```
cd /workspace/wharton/report
/workspace/venv/bin/python tools/generate_report.py \
  --phase4 /workspace/wharton/checker/recommend/phase4-replay \
  --phase5 /workspace/wharton/phase5_out --phase5-interim
```
`--phase5-interim` labels the Phase 5 numbers INTERIM in the summary header, validation table and provenance. It cannot be combined with `--strict`.

## 2. Produce fresh Phase 4 and Phase 5 output
Have Phase 4 write `decision_log.csv` and Phase 5 write the files listed in `INPUT_SCHEMA.md`, e.g. to
`/workspace/wharton/checker/recommend/phase4-export/` (Phase 4's default) and `/workspace/wharton/phase5_out/` (any folder name except dist/build/out/coverage/target).

## 3. Regenerate the report from them (final run uses --strict; only after Atlas's phase5_out is confirmed final)
```
cd /workspace/wharton/report
/workspace/venv/bin/python tools/generate_report.py \
  --phase4 /workspace/wharton/checker/recommend/phase4-replay \
  --phase5 /workspace/wharton/phase5_out \
  --strict
```
`--strict` stops with an error if any input would fall back to research data. That includes the Phase 1 signals file. The appendix charts are **intentionally research-based** (Research engine, reference window, not checker-validated): Phase 5 publishes only the 1996–now series, so `--strict` does not check them and their provenance rows say `research-engine (... intentionally not Phase 5)`. Use `--no-appendix` to omit them. A missing required
column stops with `[schema] ... missing required columns`.

## 4. Check before pasting into the report
1. Console JSON: `metrics`, `timeseries`, `decision_log` should all say `phase5` / `phase4`;
   `consistency_all_match` must be `true` (time series reproduce the metrics table's headline 1996–now CAGR and max DD within 0.1 pt).
1b. `exports/provenance.csv`: rows `signals`, `signals_latest`, `spmo_qual_monthly_returns` should say `phase1`, with today's timestamp.
1c. `grep -c "SAMPLE/FIXTURE" summary/trigger_summary.md` → must be 0 for the submission (use the replay, not fixtures); `grep -c INTERIM summary/trigger_summary.md` → 0. `exports/phase4_vs_derived.csv`: count of `MISMATCH` should be 0 (each one has a `reason`). Check T5 wording: January 2033 transfer raised by proportional sales of every overweight Section B holding, not SGOV first (approved deviation, Claire Huang, Nov 29, 2026, commit 4f37f65); if Phase 4 logs `t5_funding`, it should be `proportional_overweight`.
2. `grep -c "PENDING PHASE" summary/trigger_summary.md` → should be 0 for the final submission.
3. Open `charts/*.png`, `summary/trigger_summary.html`, `summary/limits.html`, `exports/report_tables.xlsx`.
4. `exports/provenance.csv` lists the exact file and timestamp behind every number: cite it in the appendix.
5. Re-read `summary/limits.md`: its static wording (proxies, 2025 tariff example) should still be true for the new data.

## Outputs (all overwritten on every run)
- `exports/`: decision_log, metrics (formatted) + metrics_raw, episodes (+ formatted), timeseries, consistency_check, validation (if given), provenance, trigger_summary.csv, each as CSV + Markdown + HTML; plus `report_tables.xlsx` with one sheet per table.
- `charts/`: growth.png, drawdown.png, sgov_weight.png
- `summary/`: trigger_summary.md/.html (one page), limits.md/.html

Other options: `--out DIR` (write elsewhere), `--start/--end YYYY-MM` (window for the research-engine time series, derived log, and lead charts; defaults are 1996-01 and 2026-09). Examples: `--start 1965-07 --end 2026-09` for the full-history reference, or `--start 2015-11 --end 2026-09` for the real-ETF window. `--no-appendix` skips the secondary chart folders.
