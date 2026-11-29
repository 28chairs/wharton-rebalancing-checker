# Phase 5 variance write-up

Run date: Nov 29, 2026 (PT). Targets: `reference_targets.json`, 441 values (83 primary), each quote-checked against
`optimized-triggers.md`, `trigger-market-research.md` and PRD v3. Checker code under test: snapshot
`impl_snapshots/checker-20261129-1236-f1f30695` (re-run 12:36–12:48 PT after Phase 3 made `glide_mode=research_monthly` the default) (the live `/workspace/wharton/checker` was changing during the run).

## 1. Research engine vs research documents: no variance
`python3 run_validation.py` passes **441/441** (83/83 primary). The largest gap from the research CSVs is 9e-10, except the T5
reserve, where the CSV stores `round(R)`. The snapshot, live code, data and CSV hashes all match (no drift).
The PRD v3 headline window (Jan 1996–Sep 2026) also passes: optimized 12.40% / 0.779 / −30.74%, baseline 12.37% / 0.687 / −46.69%,
original 12.04% / 0.666 / −46.41%.
The contract path (`examples/research_as_phase4.py`, targets replayed by the harness) gives identical values, so the replay
formulas are exact.

Doc-reading conventions I applied (wording, not numbers):
- The doc says T4 was in force "from Jan 1999 to Mar 2001". Mar 2001 is the month the targets are restored, which is the same
  convention the doc uses for T1 ("re-entered in Jun 2009"). The last month with the trim in force is Feb 2001.
- "T1 was defensive from Apr to Nov 2022" is read the same way: re-entry is the Nov 2022 month-end.
- A doc wording nit: T4 "fired only 6 times in 61 years (1967, 1983, 1999)" and "reduced firings from 8 to 6". The 6 and 8 are
  *state changes*. T4 actually fired 3 times (on 1967-10, 1983-06, 1999-01; off 1968-10, 1984-10, 2001-03) versus 4 times for the
  original rule. Suggest changing the report wording to "3 trim episodes (6 state changes)".
- Rounding fragility: several targets sit at 0.8–1.0 of the rounding half-unit. Examples: GFC original −44.149% → −44.1%;
  1987 optimized −23.650% → −23.6%; UMD Sep 1939 −31.45% → −31.4%. Any re-implementation that differs in the 4th decimal can flip
  these.

## 2. Built checker (Phase 1 signals → Phase 2 engine → Phase 3 targets) vs research
Phase 1 `signals_monthly.csv` matches the research signals (DD, SMA10, T4 z, T4 12-month change) to within 5e-7 in every month
from 1965 to 2026, with no missing-value mismatches. The trigger state paths are identical.

| profile | primary pass | all targets | where it differs |
|---|---|---|---|
| `shipped` (thresholds.toml + optimize defaults as checked in: `equity_adjustment_mode=backtest`, `glide_mode=research_monthly`, T2 strict, T4 ln(1.25)) | **64/64** | 321/321 | nothing |
| `research_match` (same options forced explicitly) | **64/64** | 321/321 | nothing; values identical to `shipped` |

(Original-set targets are N/A for the checker: 120 of the 441.) Previous run (12:12 snapshot): shipped 52/64, research_match 59/64.

### Resolved: root cause A (T2/T1 ordering)
`equity_adjustment_mode` now defaults to `backtest` (T2 first, then T1 scales), so OOS Sharpe 0.68, ETF CAGR 14.8%, GFC −28.4%,
2009, COVID and 2022 all match. Headline 1996: 12.40% / 0.7793 / −30.74% (identical to the research engine).

### Resolved: root cause B (T6 glide granularity), with one harness convention
Phase 3 `research_monthly` (a = clip((m−33)/27, 0, 1)) reproduces the research glide exactly:
- T5 MC (uses `optimize.research_fraction(m)` → `glide_weights_at` for each MC month): 37/37 pass; P(funded) 94.24% (target 94.2%),
  cautious 88.66% (target 88.7%).
- Rolling 5-year windows (10/50/5/35, start Q4 2030): P5 $176.31k / Median $260.81k / IQR 0.2436 (targets $176.3k / $260.8k / 0.244).

**Convention used for rolling windows:** the adapter passes `t6_fraction = research_fraction(k)` for window month k. Reason: the
research windows start in every calendar month (675 windows), but glide(i) is applied at the window's *real* quarter-ends. Phase 3's
date rule (`asof_date` → latest quarter-end ≤ data month, counted from Jan 2028) is calendar-anchored, which is correct live
(the competition starts in January), but in a window starting e.g. Feb 1968 the fake 2028 calendar puts quarter-ends one month off.
Diagnostic run with Phase 3 dates instead (`CHECKER_GLIDE_SOURCE=dates`, `results/diag_shipped_glide_dates/`): 6 primary rolling fails
(P5 $176.24k, Median $260.99k, Mean $266.66k, P95 $408.71k, seg P5 −8.38%, IQR 0.2475). This is a backtest-windowing artifact,
not a checker defect: for windows starting Jan/Apr/Jul/Oct the two give the same weights.

### New adapter convention: T2 warm-up at run start
The research engine restarts the T2 streak counters at the first month of each run; Phase 2 sees a 3-month momentum window that
reaches back before the run. The adapter now passes only in-run months (no T2 input until month 3 of a run). Without it, 66 of 675
no-glide windows differ (e.g. Feb 1968 starts with T2 on) and two secondary rolling targets fail (Median $261.31k vs $261.2k,
P(loss) 0.30% vs 0.4%). This matters only for backtest windows; a live run has full history.

### Adapter conventions (documented, not variances)
- Fresh-start month: the research never rebalances off-cycle in the first month of a run (it has no prior state). The checker
  adapter mirrors that. Without it, OOS / rolling runs that start with T4 or T1 already true would trade one to two months
  earlier.
- T2 inputs come from the research spliced MOM/MKT series. Phase 1 `spmo_return` exists only for real SPMO months (2015-11 on),
  so T2 would be skipped before then.
- The *original* trigger set is research-only (the checker implements only the optimized set), so those targets are N/A for the
  checker.

## 3. T4 threshold: research 0.22 (log) vs PRD ">25%" = ln(1.25) = 0.2231
`sensitivity/t4_threshold.py` re-ran 499 values under both thresholds: headline 1996, FULL / IS / OOS for 9 policies, the ETF
window, all episodes and trade dates, rolling windows, and the T4 on/off dates in both windows. **0 differences.**
No month with z > 2 has a 12-month change between 0.22 and 0.2231.
Caveat: 1983-05 had z = 2.21 and a change of 0.21991, which is 0.00009 below 0.22. A tiny data revision would make T4 fire one
month earlier (May instead of Jun 1983) under the 0.22 rule. Under 0.2231 the margin is larger, so ln(1.25) is the more robust
choice. The checker's Phase 2 already uses the "simple 25%" rule, which is equivalent to ln(1.25).

## 4. Other spec-interpretation probes (`sensitivity/probes.py`, research engine, one change at a time)

| change | FULL Sharpe | effect |
|---|---|---|
| T1 de-escalates 50%→35% when the drawdown recovers below 15% | 0.613 | **fails the 0.62 target**. Phase 2 has `allow_deescalation=false` (correct). |
| T1 entry month can never also be the exit month | 0.617 | events 114 vs 104. Phase 2 has `allow_same_month_redeploy=true` (correct). |
| T2 without the 1.5% filter | 0.621 | negligible |
| T4 coded as log > 0.25 (+28.4%) | 0.618 | 2 fewer events; a mistake to avoid |
| T6 quarterly k/9 steps (rolling) | — | P5 $176.0k, IQR 0.235: fails §3d |

## 5. Not covered / not in the docs
- No dollar or share trade amounts exist in the research, so trades are validated as trigger state dates.
- T3 is not backtestable.
- Dot-com T1 re-entry month: not stated in the docs.
- Original-set 1987 / 2022 returns: not stated in the docs.
- The −3%/yr, 2.5%-yield MC row: in the CSV only.
- Phase 4: `checker/recommend/phase4-export/decision_log.csv` is SAMPLE FIXTURES (80 rows, 8 runs dated 2029-04-02 to 2033-01-03,
  all `pending`, `executed=False`). Its columns match INPUT_SCHEMA.md (all 5 required + all recommended present). It is per-trade
  rows (only traded tickers), so it cannot be turned into monthly target vectors for replay; there is no historical decision log. Phase 4 does not change target weights, so the backtest numbers are determined by Phases 1–3, which are what the
  checker adapter exercises.

## 6. Provenance: research-only report inputs regenerated as Phase 5 outputs (Nov 29, 12:52 PT)
`phase5_out/t3_snapshot.csv`, `sweep_results.csv` and `sweep_t1def.csv` are generated by `validation/phase5_generators.py`. On
every run, `publish_phase5_out.py` calls it; nothing is copied from `backtest/*.csv`. Per-file provenance is in
`phase5_out/provenance_generated.json`.

| file | generator | source engine | inputs | vs research counterpart |
|---|---|---|---|---|
| `sweep_results.csv` (134 rows × 18 cols) | `gen_sweep`: grid re-declared from `backtest/sweep.py` | research engine, `validation/research_snapshot/` (byte copy; engine.py sha 91f2c2fab17e, data.py 542fe8da881d; drift check clean) | `data.build_long()` + `data.signals()` | same rows, names, columns and events; max abs diff 1.3e-15 (float noise) |
| `sweep_t1def.csv` (40 × 13) | `gen_sweep_t1def`: grid from `backtest/sweep2.py` | same | same | same rows, names, columns and events; max abs diff 6.1e-16 |
| `t3_snapshot.csv` (11 × 16) | `gen_t3` | **built checker**: Phase 2 `trigger_engine.rules.evaluate_t3` from snapshot `checker-20261129-1236-f1f30695`, thresholds.toml as shipped, as_of 2026-10-30 | Phase 1 `t3_inputs.csv` + `signals_latest.json` from `checker/snapshots/2026-11-29/`, copied to `validation/inputs/t3/` (sha 84494ddf78f6) | n_fail identical for all 11 names: act NWSA, SHOP; watch ADSK, FIG. One value difference, explained below |

The 10 research columns are kept in the same order (`ticker, FY, EPS, EPS_prev, dEPS, ROE, dROE_pts, DebtEBITDA, dLev, n_fail`).
After them come checker detail columns: n_evaluable, failed_tests, not_evaluable, checker_outcome, filing_date and asof_date.
FY and EPS match exactly. ROE, the changes and Debt/EBITDA are within 5e-7, because Phase 1 stores 6 decimals. There is one
exception:
- **FIG DebtEBITDA / dLev.** Research: −0.0459 / −0.0128 (debt divided by a *negative* EBITDA). Checker: blank, because the test is
  not evaluable when EBITDA ≤ 0 (DATA_FORMATS / Phase 2 decision).
- n_fail is 1 either way (only ROE fails), so no conclusion changes. The checker's handling is the correct one: a negative leverage
  ratio is meaningless.

The fundamentals are yfinance statements: the research pulled them live (`t3snap2.py`), and Phase 1 pulled them on Nov 29. The
values agree, but a later re-pull can change them. The generator therefore reads the frozen Phase 1 copy in `validation/inputs/t3/`.

**Checker cross-check of the sweeps** (`sweep_checker_crosscheck.py` → `results/sweep_checker_crosscheck.csv`):
- The checker can only run its own shipped settings. So the sweep rows `BASE`, `T2 k3 d0.015 s0.1 exithold` (= T2 optimized) and
  `T4 z2.0 d120.22 trim0.5 zexit0.5` (= T4 optimized) were re-run through the checker pipeline: IS/OOS/FULL CAGR, Vol, Sharpe,
  MaxDD and Calmar match to 1e-16.
- The other 131 + 40 parameter variants are research-engine only, because the checker has no switch for deploy mode, scaled T1,
  DM-T2 and similar variants.

**validation.csv** gains 3 T3 rows. They compare the research vs checker act list, watch list and per-ticker n_fail; all pass. These
rows fill the report's T3 "Checker reproduction (Phase 5)" cell, which was the last Phase 5 placeholder.

**Report checks** (output in /tmp):

| command | exit | result |
|---|---|---|
| `--phase5 phase5_out` | 0 | metrics, timeseries, t3, sweeps: phase5; consistency_all_match true; 6 placeholders, all `[PENDING PHASE 4]` |
| `--phase5 phase5_out --phase4 checker/recommend/phase4-export --phase4-sample --strict` | 0 | nothing flagged; 0 placeholders; log labelled SAMPLE/fixture |
| `--phase5 phase5_out --strict` (no Phase 4) | 1 | `--strict: these inputs did not come from Phase 4/5: ['decision_log']` |
