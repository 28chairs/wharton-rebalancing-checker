# Phase 5 variance write-up

Run date: Nov 29, 2026 (PT). Targets: `reference_targets.json`, 441 values (83 primary), each quote-checked against
`optimized-triggers.md`, `trigger-market-research.md` and PRD v3. Checker code under test: snapshot
`impl_snapshots/checker-20261129-1212-35f0d766` (the live `/workspace/wharton/checker` was changing during the run).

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

| profile | primary pass | where it differs |
|---|---|---|
| `research_match` (T2 strict, `equity_adjustment_mode=backtest`, `t6_convention=backtest`) | 59/64 | **T6 glide only** (rolling windows, T5 MC dollar figures). Every headline, full, IS, OOS, ETF, episode and trade-date target matches exactly. |
| `shipped` (thresholds.toml as checked in: `prd_literal`, `ten_step`) | 52/64 | T2 ordering (`prd_literal`) + T6 glide |

### Root cause A: `equity_adjustment_mode = "prd_literal"` (shipped default)
The PRD §5 literal order applies T1 first and then shifts T2's 10 points, so the shift is a full 10 points of the portfolio even
when T1 has cut equities to 50–65%. The research applies T2 first and then T1 scales everything, so the shift shrinks to
10 × (1 − SGOV)/0.95. I confirmed this is the only non-glide cause: shipped + `backtest` order reproduces research_match exactly,
and the inclusive-vs-strict T2 shortfall setting changes nothing.
Effect: headline 1996 Sharpe 0.7798 vs 0.7793 (both round to 0.78, so the headline passes). Failures:
- OOS Sharpe 0.6853 → 0.69 (target 0.68).
- ETF CAGR 14.75% (target 14.8%).
- GFC −28.26% (target −28.4%), 2009 +33.91%, COVID +18.26% / worst −13.37%, 2022 −19.36%.
**Decision needed (Roy / Phase 3 owner + Claire):** either ship `backtest` order (the numbers then match the report), or keep
`prd_literal` and quote those episode figures from the checker, not the research.

### Root cause B: T6 glide granularity (both profiles)
The research glide is **monthly linear**: a = (m − 33)/27, used at each quarter-end rebalance (m = 35, 38, …). The MC
rebalances Section B monthly to it. Phase 3 steps by **calendar quarter**:
- `ten_step`: 2030Q4 = 1/10 … 2033Q1 = 10/10.
- `backtest`: a = k/9 at quarter *starts*. The research engine rebalances at quarter *ends*, two months later on the monthly
  line, so even the `backtest` convention lags the research weights.

Effect on the primary rolling row (optimized, 10/50/5/35, start Q4 2030; target P5 / Median / P95 / IQR):
- target: $176.3k / $260.8k / $407.6k / 0.244
- research_match: 176.3 / 260.85 / 409.9 / 0.249
- shipped: 176.3 / 260.1 / 406.8 / 0.241

T5 P(funded) is 94.26% under shipped (target 94.2%, fails by 0.01 pt) and 94.25% under research_match (passes). The cautious
case is 88.67% (passes in both).
None of this changes a conclusion in the report: P(loss) is 0.4% in all three, the IQR still narrows versus no glide, and
P(funded) stays at 94–95% (89% in the cautious case). But the exact §3d / §3e figures are not reproduced.
**Options:** (a) add a Phase 3 convention that uses the research's monthly a = (m−33)/27 at each rebalance month; or (b) keep
quarterly steps and re-quote §3d / §3e from the checker (`results/checker_shipped/phase6/glide.csv`, `t5_mc.csv`).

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
- Phase 4 (`recommend/`) produces per-run trade lists and a decision log; no historical decision log or `phase4_out/` exists
  yet. Phase 4 does not change target weights, so the backtest numbers are determined by Phases 1–3, which are what the
  checker adapter exercises.
