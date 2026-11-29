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

## 7. Phase 4 historical replay (Jimmy) vs research engine, 1996-01..2026-09 (Nov 29, 1:00–1:10 PM PT)
Replay under test: `checker/recommend/phase4-replay/decision_log.csv`, 1,919 trade rows over 151 runs. It is byte-identical to
`phase4-export/decision_log_replay_1996_2026.csv` and comes with its JSONL log. Frozen copies with sha256 are in
`validation/inputs/phase4_replay/`. I did not re-run the replay (`--overwrite` not used).

Independent diff: `validation/phase4_replay/compare_replay.py` → `results/phase4_replay/`. It imports nothing from
`checker/recommend`. It rebuilds the price book (Phase 1 `monthly.csv` adj_close, back-extended with the research sleeve
series), the replay NAV (from the logged trades) and the research states, targets, trades and metrics (`research_snapshot`).

| check | result |
|---|---|
| NAV rebuilt from the logged trades vs logged `section_b_value` | max diff $0.005 at 151 runs; trade prices identical (rel. 3e-15) |
| T1 / T2 / T4 state-change months | **identical** (T1 22 changes incl. tiers, T2 24, T4 2) — the report's own Phase 4 vs derived check also shows 50 match / 0 mismatch |
| Phase 3 targets at all 151 runs (SPMO/QUAL/growth/SGOV) | **identical**, max diff 2.8e-17. The growth split across the 11 names is IPS-proportional (dev 2.8e-17) |
| run (trade) dates | **identical**: 151 research rebalance months (quarter-ends + state changes) = 151 replay runs |
| post-trade weights vs targets | within 0.16 pt (whole shares) |
| trade sizes per sleeve (% of NAV, signed) | median abs diff 0.32% of NAV, max 2.43% (2026-06); mean turnover per run 8.06% replay vs 7.96% research. Cause: the single names drift differently from GRO between runs, so the amounts needed to get back to the same target differ. Targets and dates are the same. |
| research `timeseries.csv` (phase5_out) vs research engine | max return diff 4e-16; target weights = replay targets exactly |
| monthly returns, replay vs research | correlation 0.993, tracking error 1.6%/yr; end wealth 1.25× research |

Metrics, HEADLINE 1996-01..2026-09:

| | CAGR | Sharpe | max DD (peak → trough) |
|---|---|---|---|
| research optimized (reference headline) | 12.40% | 0.779 | −30.74% (2000-03 → 2002-09) |
| replay (rebuilt NAV) | 13.21% | 0.832 | −28.78% (2007-10 → 2009-02) |

Episode worst drawdowns, replay vs research: dot-com −27.40% vs −30.74%; GFC −28.78% vs −28.44%; COVID −13.40% vs −13.28%;
2022 −22.14% vs −21.19%. The SGOV peaks Jimmy lists (52.0% 2002-08, 56.1% 2008-11, 50.0% 2020-03) are reproduced exactly. They are
month-end weights after drift in months without a run, not weights right after trades.

**Jimmy's claims:**
- Trigger months identical: verified.
- Targets within 1e-6: verified (2.8e-17).
- Max DD −28.8% vs −30.7%: verified.
- CAGR 13.2% vs 12.4%: verified.
- Episode figures: verified.
- His three causes are right, but they are far from equal. Single names explain ~94% of the drawdown gap.

**Decomposition** (fractional simulator, `results/phase4_replay/decomposition.csv`; step L0b reproduces the engine exactly):

| step | CAGR | Sharpe | max DD | Δ max DD (pts) | share of gap |
|---|---|---|---|---|---|
| L0 research engine (5 bps costs) | 12.395% | 0.7793 | −30.742% | | |
| L1 no trading costs | 12.439% | 0.7823 | −30.627% | +0.114 | 5.8% |
| L2 replay run dates + targets | 12.439% | 0.7823 | −30.627% | 0 | 0% |
| L3 Phase 1 SPMO/QUAL/SGOV prices | 12.439% | 0.7823 | −30.627% | 0 | 0% (returns equal the research series within 1e-6) |
| L4 single growth names instead of GRO (BusEq before 1999-04, QQQ after) | 13.211% | 0.8322 | −28.789% | +1.838 | 93.7% |
| L5 replay as logged (whole shares, $100 minimum, SGOV sweep) | 13.213% | 0.8324 | −28.779% | +0.010 | 0.5% |

Applying the single names directly on L1 (the other order) gives the same L4 numbers, so the attribution does not depend on order.
- CAGR gap (+0.82 pt): costs +0.04, single names +0.77, whole shares +0.00.
- Why the drawdown improves: the replay's real names that traded in 2000–02 (MSFT, ADBE, ADSK, SCHL, TSM) fell less than BusEq/QQQ,
  so the dot-com drawdown shrinks to −27.4%. The worst drawdown then becomes the GFC, where the replay is slightly *worse* (−28.8%
  vs −28.4%).

**Unexplained variance:** none. After the four steps, the residual is 0 in max DD, CAGR and Sharpe at the printed precision. Not
separated: the whole-share, $100-minimum and SGOV-sweep effects are measured together (+0.01 pt).

**Caveats for the report (not defects):**
1. **Hindsight selection.** The replay holds today's 11 growth names back to 1996. Names that listed later (AVGO 2009, SHOP 2015,
   DUOL 2021, FIG 2025, …) use the GRO proxy before listing. The +0.8 pt CAGR and the smaller drawdown come from that selection, so
   they are not evidence for the triggers.
2. T3 is skipped in all 369 months, because no point-in-time fundamentals exist.
3. `approval_status` is `replay-auto`, which is not one of the schema's pending/approved/rejected. The report labels it as a
   historical replay (simulation).

**Headline decision:** unchanged. The report leads with the reference (research = documents) numbers: 12.4% / 0.78 / −30.7% vs
baseline 12.4% / 0.69 / −46.7%. The replay is shown as the Phase 4 reproduction:
- `validation.csv` gains 7 rows:
  - T1/T2/T4 state months identical;
  - targets identical;
  - a "like-for-like" CAGR/Sharpe/MaxDD check (research rules on the replay's own prices vs the replay; passes within rounding).
- `phase5_out/replay_variance.csv` holds the ladder above.
- `phase5_out/trade_log.csv` and `decision_log.csv` come from the replay (`publish_phase5_out.py`).
