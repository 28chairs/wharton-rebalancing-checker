# Phase 6 input contract (what Phase 4 and Phase 5 should write)

`tools/generate_report.py` reads two optional directories. Every file is optional: if a file is
missing, the script falls back to the research backtest in `/workspace/wharton/backtest/` (read-only)
and labels the output `research-fallback` / `research-engine`. With `--strict` the run fails instead
of falling back, which is what to use for the final submission run.

All files are UTF-8 CSV with a header row. Fractions are decimals (0.125 = 12.5%), not percents.
Months are `YYYY-MM`; dates are `YYYY-MM-DD`. Extra columns are allowed and passed through to the exports.

## Phase 4 (Jimmy): `--phase4 DIR`

Current locations (pass explicitly; nothing is hardcoded):
- **Report input:** `/workspace/wharton/checker/recommend/phase4-replay/decision_log.csv`: historical replay 1996-01..2026-09, 1,919 rows / 151 runs, `mode=replay`, `approval_status=replay-auto`, `executed=False`. Rebuild from `/workspace/wharton/checker`: `/workspace/venv/bin/python -m recommend replay --overwrite` (writes `recommend/phase4-replay/` by default), or `python -m recommend export-replay --phase6-dir recommend/phase4-replay` to re-export from the existing replay log.
- Sample export: `/workspace/wharton/checker/recommend/phase4-export/decision_log.csv`.
Regenerate from `/workspace/wharton/checker`: `/workspace/venv/bin/python -m recommend --log <log.jsonl> export-phase6 [--out-dir DIR]`.
Without `--log` the live log is used, which is empty today, so the file is **header only**; the report then says "no checker runs logged yet".
The current file is built from `recommend/examples/sample_decision_log.jsonl`: **8 FIXTURE runs, all pending approval**.

### `DIR/decision_log.csv` (append-only checker log, one row per recommended trade; a run with no trades = one row with blank trade fields)
| column | required | type | meaning |
|---|---|---|---|
| run_date | **yes** | date | checker run date |
| data_timestamp | **yes** | date/time | timestamp of the market data used |
| triggers_fired | **yes** | text | `;`-separated trigger ids that fired, e.g. `T6;T2` (empty if none) |
| reason | **yes** | text | plain-English reason line (PRD §7) |
| approval_status | **yes** | text | `pending` / `approved` / `rejected` / `replay-auto` (historical replay: no human approval). Other values print a warning |
| approved_by, approved_at, executed | recommended | text/date/bool | human approval gate (PRD §8). `executed` is `True`/`False`; parsed case-insensitively (`true/false`, `1/0`, `yes/no`); blank or anything else = unknown (shown as `mixed/blank`, never guessed) |
| section_b_value | recommended | float $ | Section B value at run |
| trade_ticker, trade_side, from_weight, to_weight, amount_usd, shares | recommended | text/float | trade list (PRD §7) |
| t1_sp500_dd, t1_sp500_close, t1_sma10, t1_state | recommended | float/text | T1 inputs and state |
| t2_streak_months, t2_cum_shortfall, t2_state, t2_mv_tilt | recommended | int/float/text | T2 inputs, state, logged mean-variance tilt. `t2_cum_shortfall` is **signed**: the sum of SPMO − S&P monthly returns over the last 3 months, negative = SPMO trailing (same sign as Phase 1 `t2_spmo_minus_spx_month`); T2 needs ≤ −0.015 |
| t3_fails | recommended | text | e.g. `NWSA:2;SHOP:2;ADSK:1` |
| t4_relpb_z, t4_relpb_d12, t4_state | recommended | float/text | T4 inputs and state |
| t5_funding_ratio, t5_projected_gap | recommended | float | T5 watch values |
| t6_step | recommended | text | e.g. `2 of 10` |
| not_fired_summary | recommended | text | PRD §7 "Not fired" line |

| asof_date, run_id, trade_kind | extra (Phase 4 adds them) | date/text/text | tolerated and passed through; `run_id` groups rows into runs, `asof_date` gives the data month |
| t6_glide_fraction | extra (trailing) | float | glide progress = (m − 33)/27 at quarter-end, m = months from Jan 2028 = clip((m−33)/27, 0, 1) (PRD commit 1724a65: Q4 2030 = 2/27 is the first move; the January 2033 run on Dec 2032 data = 26/27, ≈ 10.9/49.6/5.6/33.9; exact end mix the following quarter); shown in `exports/phase4_runs` and the T6 summary cell |
| mode, data_notes | extra (replay) | text | `mode=replay` marks historical replay rows; `data_notes` lists proxies and skipped triggers (e.g. `skipped: T3 ...`) |

**trade_kind and SGOV netting.** SGOV is netted to **one trade per run**. `trade_kind` is:
`rebalance` (to_weight = Phase 3 target), `rebalance+sweep` (the net SGOV trade; to_weight = Phase 3 target, the actual end weight after the cash sweep is in `reason`),
`sweep` (to_weight = post-sweep weight), or blank (run with no trades). `amount_usd` for SGOV is already net. The report **counts rows, never sums
amounts by trade_kind**, so nothing is double counted. None of these values implies a release.

**Approval values / data kind.** The report sets `data_kind` and labels everywhere (summary header, Phase 4 column title, decision-log title, provenance):
- `historical replay (simulation)` if any row has `mode = replay` or `approval_status = replay-auto` (takes precedence);
- `sample/fixture` if any `run_date` is in the future or `--phase4-sample` is passed;
- otherwise `live`; a header-only file = "no checker runs logged yet".

**Per-trigger state columns used by the comparator:** `t1_state` ∈ {`normal`, `defensive`, `escalated`} = SGOV tier 0 / 1 (35%) / 2 (50%);
`t2_state`, `t4_state` ∈ {`not_fired`, `fired`, `active`, `released`, `skipped`}. A T1 move from `defensive` to `escalated` is an **escalation**, not a new fire.

Agreed conventions with Phase 4 (Nov 29, 2026):
- **`triggers_fired` = triggers in effect (fired or active), `;`-joined in PRD priority order; released triggers are excluded.** A run where a trigger is released therefore has an empty (or smaller) `triggers_fired`. The report reads the release from the reason text (`"T1 released ..."`) or a `trade_kind` containing `release`, and counts it as a release, not a missing fire. An empty month is never flagged as a mismatch.
- `t2_cum_shortfall` is signed (negative = trailing), as above.
- `executed` is `True`/`False` (robust parsing as above).

How the report uses the log:
- The summary column counts, per trigger, the runs in which it was in effect and the runs in which it was released, plus their approval status (`exports/phase4_runs.csv`).
- `exports/phase4_vs_derived.csv` compares T1/T2/T4 state changes month by month (by `asof_date` month) against the research-derived log. T1 changes are tier transitions from `t1_state` (fire 0→1/2, escalation 1→2, release →0; the derived side reads the tier from its SGOV weight). T2/T4 changes = entering/leaving `triggers_fired`, or `released` in `t2_state`/`t4_state` or the reason text. It covers every Phase 4 run month **and** every derived change month inside the Phase 4 window (a derived change with no Phase 4 run is a MISMATCH). Each MISMATCH carries a `reason`. Months outside the derived log's window are labelled, not flagged.
- `exports/phase4_vs_derived_counts.csv`: fires / escalations / releases per trigger, Phase 4 vs derived, over the Phase 4 window.
- **Replay / sample / live:** see "Approval values / data kind" above. Replay is labelled **historical replay (simulation)**, sample **SAMPLE/FIXTURE data (not live decisions)**.
- **T5 funding order (decided):** in January 2033 the transfer is raised by selling down every overweight Section B holding proportionally (sized to each holding's overweight against target), not SGOV first. Approved deviation from the PRD, signed off by Claire Huang on Nov 29, 2026 (PRD/README commit 4f37f65); SGOV-first remains an optional setting.
- **Expected value `t5_funding = "proportional_overweight"`** (optional extra column or `data_notes` token from Phase 4, on T5 runs). Any other value (e.g. `sgov_first`) means the run used the optional SGOV-first setting and should be flagged against the approved order. The current replay (1996–2026) has no T5 event, so this column may be absent; the report does not require it.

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

## Phase 1 signals (Nova's data pipeline): `--signals-dir DIR` (default `/workspace/wharton/checker/store`)

Spec: `/workspace/wharton/checker/DATA_FORMATS.md` v1.1. The report reads:

| file | used for | columns read |
|---|---|---|
| `DIR/signals_monthly.csv` | T1/T2/T4 latest readings, T2 hit-rate signal months | month, month_complete, t1_sp500_close, t1_sp500_dd, t1_sma10, t2_spmo_minus_spx_month, t4_relpb_z, t4_relpb_d12 (required) |
| `DIR/signals_latest.json` | latest readings (`t4_latest_french`, `latest_complete_month` incl. T4 nowcast, `current_partial_month`) | optional; derived from the CSV if missing |
| `--checker-monthly` (default `/workspace/wharton/checker/snapshots/latest/monthly.csv`) | SPMO and QUAL `ret_m` (monthly total return) for the T2 hit rate's 6-month follow-up | month, ticker, month_complete, ret_m |

Rules the report applies:
- Only rows with `month_complete = True` are used; the current partial month is shown as "not acted on".
- `t1_sp500_dd` is a **positive** decimal drawdown (0.10 = 10% below the 52-week high).
- `t4_relpb_d12` is a **12-month LOG change** of the relative multiple. The T4 test is
  `t4_relpb_z > 2 and t4_relpb_d12 > ln(1.25) = 0.2231`; the report prints the percent change as `exp(d12) − 1`.
  `t4_relpb_z` is the z-score of the log relative P/B and is used as-is.
- T4 values without `_nowcast` are official (French) months only. The XLK/SPY `_nowcast` values are printed as a labelled proxy and never used for firing.
- T2 hit rate = months ending a run of 3 consecutive negative `t2_spmo_minus_spx_month` values; follow-up = sum of the next 6 months of SPMO − QUAL `ret_m` (same definition as the research script). The latest T2 reading applies the full PRD rule (3 negatives **and** 3-month sum ≤ −1.5%).
- If `signals_monthly.csv` is missing, the report falls back to the research `backtest/data.py signals()` (mapped to these names) and `exports/provenance.csv` says `research-fallback (Phase 1 signals_monthly.csv missing)`. With `--strict` it stops instead.
- The research backtest engine (metrics, time series, derived log) still runs on the research signals; Phase 1 matches them exactly over 1963-07..2026-09 (checked Nov 29, 2026), and Phase 5 replaces the engine outputs.
