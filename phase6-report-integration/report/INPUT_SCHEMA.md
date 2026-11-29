# Phase 6 input contract (what Phase 4 and Phase 5 should write)

`tools/generate_report.py` reads two optional directories. Every file is optional: if a file is
missing, the script falls back to the research backtest in `/workspace/wharton/backtest/` (read-only)
and labels the output `research-fallback` / `research-engine`. With `--strict` the run fails instead
of falling back, which is what to use for the final submission run.

All files are UTF-8 CSV with a header row. Fractions are decimals (0.125 = 12.5%), not percents.
Months are `YYYY-MM`; dates are `YYYY-MM-DD`. Extra columns are allowed and passed through to the exports.

## Phase 4 (Jimmy): `--phase4 DIR`

### `DIR/decision_log.csv` (append-only checker log, one row per recommended trade; a run with no trades = one row with blank trade fields)
| column | required | type | meaning |
|---|---|---|---|
| run_date | **yes** | date | checker run date |
| data_timestamp | **yes** | date/time | timestamp of the market data used |
| triggers_fired | **yes** | text | `;`-separated trigger ids that fired, e.g. `T6;T2` (empty if none) |
| reason | **yes** | text | plain-English reason line (PRD §7) |
| approval_status | **yes** | text | `pending` / `approved` / `rejected` |
| approved_by, approved_at, executed | recommended | text/date/bool | human approval gate (PRD §8) |
| section_b_value | recommended | float $ | Section B value at run |
| trade_ticker, trade_side, from_weight, to_weight, amount_usd, shares | recommended | text/float | trade list (PRD §7) |
| t1_sp500_dd, t1_sp500_close, t1_sma10, t1_state | recommended | float/text | T1 inputs and state |
| t2_streak_months, t2_cum_shortfall, t2_state, t2_mv_tilt | recommended | int/float/text | T2 inputs, state, logged mean-variance tilt |
| t3_fails | recommended | text | e.g. `NWSA:2;SHOP:2;ADSK:1` |
| t4_relpb_z, t4_relpb_d12, t4_state | recommended | float/text | T4 inputs and state |
| t5_funding_ratio, t5_projected_gap | recommended | float | T5 watch values |
| t6_step | recommended | text | e.g. `2 of 10` |
| not_fired_summary | recommended | text | PRD §7 "Not fired" line |

The trigger summary column "Fired in live log (Phase 4)" counts distinct `run_date`s whose `triggers_fired` contains each trigger id.

## Phase 5 (Atlas): `--phase5 DIR`

The metric files intentionally use **the same columns as the research CSVs**, so Phase 5 can write the
same frames under these names.

| file | same schema as | required columns |
|---|---|---|
| `metrics.csv` | `backtest/results_main.csv` | config, period, CAGR, Vol, Sharpe, Sortino, MaxDD, Calmar, turnover, trig_events |
| `timeseries.csv` | (new) | date (`YYYY-MM`), config, value (growth of $1), w_SPMO, w_QUAL, w_GROWTH, w_SGOV (target weights after triggers) |
| `episodes.csv` | `backtest/results_episodes.csv` (wide) **or** long: episode, config, sp500_tr, period_return, worst_dd | episode |
| `etf_era.csv` | `backtest/results_etf_era.csv` | sleeve, config, CAGR, Sharpe, MaxDD |
| `glide.csv` | `backtest/results_glide.csv` | triggers, glide_end, glide_start, n_windows, Median, P_loss, seg31_33_IQR |
| `t5_mc.csv` | `backtest/results_t5_mc.csv` | scenario, reserve_yield, reserve, policy, P_funded_with_B |
| `t3_snapshot.csv` | `backtest/t3_snapshot.csv` | ticker, n_fail |
| `sweep_results.csv`, `sweep_t1def.csv` | same names in `backtest/` | name, FULL_Sharpe / IS_Sharpe, OOS_Sharpe |
| `validation.csv` | (new) | trigger (`combined`, `T1`..`T6`), metric, research_value, checker_value, pass; optional tolerance |

Naming rules the summary relies on:
- `config` values must include exactly `Baseline (quarterly rebalance only)`, `Combined original (T1+T2+T4)`,
  `Combined optimized (T1+T2+T4)`, and the per-trigger names used in `results_main.csv`
  (e.g. `T1 optimized (defensive tiers + SMA re-entry)`). In `timeseries.csv` the short aliases
  `baseline` / `original` / `optimized` are also accepted.
- `period` values must start with `HEADLINE`, `FULL`, `IS` or `OOS`.
- The Phase 6 report **leads with** `HEADLINE 1996-01..2026-09` (January 1996–September 2026). If this period is missing, the generator computes it by running the research engine. `FULL 1965-07..2026-09` is the full-history reference. The real-ETF window (2015-11..2026-09) lives in `etf_era.csv` and in appendix charts, not in the lead.
- Default `timeseries.csv` coverage is 1996-01..2026-09, matching the lead window.
- `validation.csv` rows fill the "Checker reproduction (Phase 5)" column; a trigger with no row stays `[PENDING PHASE 5]`.

Not taken from Phase 4/5 yet: the T4 "latest reading" and the T2 hit-rate line in the summary are
recomputed from the research signals (`backtest/data.py` on `/workspace/wharton/data`). If Phase 1
publishes a signals file later, switch those two lines to it.
