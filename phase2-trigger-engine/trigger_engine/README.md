# Phase 2: trigger detection engine (Section B)

Educational research tool for the Wharton competition. It is **not tax or investment advice**.
The checker recommends and a person approves. Section A is read only.

Phase 2 turns Phase 1 data into **trigger states**: for each of T1–T6 it reports whether the trigger
fired, the input values it used, and a factual reason. It carries the T1, T2, T3 and T4 state between
runs. **Phase 2 emits no target weights.** Weights, the PRD §5 conflict rules and the T5 funding plan
belong to Phase 3 (`optimize/`), which reads `EngineState` through `optimize.adapters.states_from_engine`.

## Layout
| file | role |
|---|---|
| `../config/thresholds.toml` | the single config file: every threshold, window and date (shared; Phase 3 reads it too; the glide mode lives in optimize/config.py) |
| `config.py` | loads and validates the TOML into frozen dataclasses |
| `inputs.py` | the input interface (`CheckerInputs` and friends), named after DATA_FORMATS.md v1.1 |
| `phase1.py` | adapter: `store/signals_monthly.csv`, `signals_latest.json` and `t3_inputs.csv` → `CheckerInputs` |
| `rules.py` | `evaluate_t1` … `evaluate_t6`: pure, deterministic rule functions |
| `state.py` | `EngineState`, which round-trips to JSON |
| `resolver.py` | `order_fired`: orders and labels the triggers in effect by PRD §5 priority. It builds no weights |
| `trading_calendar.py` | the `run_date` rule: next NYSE trading day |
| `engine.py` | `evaluate(inputs, state, cfg)` → `EngineResult` |
| `__main__.py` | CLI |
| `../tests/test_*.py` | Phase 2 tests (`../tests/phase1/` belongs to Phase 1) |

## Run
```
cd /workspace/wharton/checker
python3 -m pytest -q tests --ignore=tests/phase1          # Phase 2 suite
python3 -m trigger_engine --inputs run.json --state state.json --write-state   # one run (JSON in, JSON out)
python3 -c "from trigger_engine.phase1 import inputs_from_store; from trigger_engine import evaluate; \
print(evaluate(inputs_from_store(t3_csv='snapshots/latest/t3_inputs.csv')).to_json(indent=2))"
```

## Output contract (`EngineResult.to_dict()`, output_version 2)
```
asof_date        data date, a calendar month-end (e.g. 2030-12-31); "as_of" is the same value, kept for older readers
run_date         checker run date (e.g. 2031-01-02); see "Dates" below
fired            triggers in effect after this run, in PRD §5 order (T5, T6, T1, T4, T2, T3)
fired_detail     the same list with the priority rank, a label and the status
changed          triggers whose status is fired or released this run
rebalance_due    true on a quarter-end data date or when any trigger fired or was released; rebalance_reasons says why
signals.Tn       {trigger, status, active, state_changed, reason, values}
warnings         skipped triggers (missing or stale data) and other notes
state            EngineState, to persist and pass to the next run and to Phase 3
```
`status` takes one of these values: `fired` (new or escalated this run), `active` (still in effect), `released` (T1 redeploy,
T2 hold over, T4 restore or T3 restore), `not_fired`, `watch` (T5), `pending_review` (T3 waiting for the human
gate), `skipped` (missing, stale or incomplete-month data, with the state left unchanged), and `not_scheduled`.
`active` = the trigger should change Phase 3's targets after this run.

`EngineState` (JSON): `version, last_as_of, asof_date, run_date, t1{stage normal|defensive|escalated, since, entered},
t2{active, start_month, end_month}, t3{cuts{name: {fired_on, failed_tests, review pending|confirmed|rejected,
cut_fraction}}}, t4{active, since}`. `cut_fraction` is kept only so older state dicts still load. Phase 2 leaves
it `null`, and Phase 3 sizes the cut from config.

## Rules (PRD §4; thresholds in config)
General rule (decided 2026-11-29): where the PRD is silent, Phase 2 matches the research engine
`backtest/engine.py` `run()` so Phase 5 can reproduce the results. `thresholds.toml` cites the line for each choice.

- **T1**: fires on drawdown ≥ 10% (inclusive; `t1_sp500_dd` positive, else 1 − close/52w high) and escalates at ≥ 15%. It redeploys on a month-end close strictly above the 10-month MA (`t1_sma10`). States: normal → defensive → escalated → normal.
  - *Same-month redeploy is allowed*, as in engine.py: the entry check (line 56) and the SMA exit (lines 64–67) run in the same iteration. A month that crosses 10% while closing above the MA ends with T1 normal.
  - *No step-down* from escalated to defensive: engine.py ratchets `t1_maxdd` (line 57) and takes the tier from it (line 83), and resets only at exit (line 67).
- **T2**: SPMO must trail the S&P 500 strictly (`x < 0`, engine.py line 36) in each of the last 3 months. The total shortfall is the plain **sum** of the monthly differences (line 39) and must be **strictly** more than 1.5% (`cum < -delta`, line 40), so exactly 1.5% does not fire.
  - Hold is 6 months (lines 41–45): a signal in 2029-01 ends at the 2029-07 run. No early exit, no re-fire during the hold, and it retests the month after.
  - Difference from engine.py: a missing month skips T2 (PRD §6), where `np.nansum` would count it as 0.
- **T3**: uses **annual fiscal-year figures** (latest FY vs prior FY). Quarterly YoY rows are logged as an early warning only.
  - Tests: EPS < −10%, ROE < −3 pts, Debt/EBITDA > +0.5× (all strict).
  - Not evaluable: negative or zero prior EPS makes the EPS test not evaluable. A missing debt line or EBITDA ≤ 0 makes Debt/EBITDA not evaluable. Each case is logged.
  - Firing: a name fires with ≥ 2 failures among the tests that can be evaluated.
  - **Human gate**: a new signal is `pending_review` with action `halve`, including when all 3 tests fail. The reviewer passes `t3_reviews[name]`: `True`/`{"decision": "confirm"}` (halve), `{"decision": "confirm", "action": "exit"}` (allowed only when all 3 failed), `False`/`{"decision": "reject"}` (one-time item), or `{"decision": "clear"}`. Every decision is appended to the cut's `review_log` with reviewer and note.
  - **No automatic restore**: a cut stays even if later data shows fewer than 2 failures (`held_below_threshold`). It ends only when a person clears it on a quarter-end run. A clear on any other run is logged and ignored. Cleared names move to `t3.cleared`.
  - If the failed tests change after a review, the review is kept, `rereview` is set and the change is logged.
  - Phase 2 records the action (`halve`/`exit`) only. Phase 3 sizes the cut.
- **T4**: fires when z > 2 and the 12-month log change `t4_relpb_d12` > ln(1.25) = 0.2231 (strict, from config). It restores when z < 0.5 (strict, as engine.py lines 48–51). The backtest used 0.22 (line 49 / configs.py); Atlas is measuring the difference. Uses the latest French month at or before the run month, never the nowcast.
- **T5**: each January from 2029 to 2032, flags *watch* if A < 95% of 300,000·1.07^(t−2027) **and** A·1.05^(2033−t) < $458,112 (both strict). In January 2033 it reports the shortfall and min(shortfall, Section B) in dollars. The funding plan belongs to Phase 3.
- **T6**: reports Phase 3's glide position for trades on the **trade date** (`run_date`; default the next NYSE trading day after asof_date). `glide_progress` calls `optimize.targets.glide_fraction(asof_date, run_date)`; nothing is hand-computed:
  - `fraction`: the glide fraction Phase 3 applies. Default `glide_mode = "research_monthly"` (set in `optimize/config.py`, not in thresholds.toml): a = clip((m − 33)/27, 0, 1) at the latest quarter-end month <= asof_date (m = months since 2028-01). Also `glide_mode`, `evaluated_month`, `m`.
  - `quarter` / `of` / `quarter_label`: Phase 3's trade-quarter label (`optimize.glide_step`, the "quarter X of N" Phase 4 shows). Under research_monthly it is a label, not the fraction. `step` / `steps` / `step_label` carry the same label for `recommend/decision_log.py`.

  | asof_date | run_date | label | fraction (research_monthly) |
  |---|---|---|---|
  | 2030-08-31 | 2030-09-03 | quarter 0 of 10 (`not_scheduled`) | 0 |
  | 2030-09-30 | 2030-10-01 | quarter 1 of 10 (fired) | 0 (m = 32) |
  | 2030-12-31 | 2031-01-02 | quarter 2 of 10 | 0.074074 (2/27) |
  | 2031-03-31 | 2031-04-01 | quarter 3 of 10 | 0.185185 (5/27) |
  | 2032-09-30 | 2032-10-01 | quarter 9 of 10 | 0.851852 (23/27) |
  | 2032-12-31 | January 2033 | quarter 10 of 10 | 0.962963 (26/27) |
  | 2033-03-31 | 2033-04-01 | quarter 10 of 10 | 1.0 |

  An explicit `run_date` input is passed through. If `optimize` cannot be imported, the label is still filled and `fraction` is None (stated in the reason).
  `[t6] step_convention` / `total_steps` are retired; config.py rejects them with a pointer to `glide_mode`.
- **month_complete=False**: no rule is evaluated and state is unchanged.
- **Missing input**: the trigger is skipped with a reason and its state is left unchanged.

## Staleness (config `[staleness]`; stale ⇒ skip the trigger and log why, state unchanged)
| input | limit | measured |
|---|---|---|
| prices: T1 market data, T5 holdings | > 5 NYSE trading days | trading days after the data's `asof_date` up to the run's asof_date |
| fundamentals: T3 annual rows (10-K/20-F) | > 455 days after filing | calendar days from `filing_date` (t3_inputs.csv, DATA_FORMATS v1.3) to asof_date. A stale annual row makes all three tests not evaluable for that name (`outcome = "not_evaluable_stale"`, logged in `not_evaluable` and `stale`); an existing cut is kept |
| fundamentals: T3 quarterly early-warning rows | > 120 days after filing | same measure; stale rows are dropped from the early warning and logged in `early_warning_stale` |
| French data: T4 | > 2 months behind | month index of the French month vs the run month |
Data dated after the run's asof_date is always stale (no look-ahead; e.g. a 10-Q filed 2026-11-04 is not used for asof 2026-10-30).
Blank `filing_date`: with `fundamentals_missing_filing_date = "use_period_end"` the age is measured from `period_end`
and each fallback is logged in `values["filing_date_fallback"]` and the reason; `"skip"` skips the name.
The retired single key `fundamentals_max_days_after_filing` is rejected by `config.py`.
Real snapshot (asof 2026-10-30): all 11 annual rows fresh (84-316 days after filing); NWSA and SHOP fire (eps+roe) as pending-review halves; 6 quarterly rows are filed after asof and logged as stale.

## Dates
`asof_date` = `CheckerInputs.as_of`, the calendar month-end of the data month (quarter-end on quarterly runs).
`run_date` = `CheckerInputs.run_date` if supplied. Otherwise it is the **next NYSE trading day** after asof_date,
from a weekday-plus-holidays rule in `trading_calendar.py`: weekends, plus New Year's, MLK, Presidents', Good Friday,
Memorial, Juneteenth, July 4, Labor, Thanksgiving and Christmas, with Saturday holidays observed Friday and Sunday
holidays Monday, and no Friday close for a Saturday New Year's. For example, 2030-12-31 gives 2031-01-02.
Unscheduled closures aren't known in advance, so pass run_date explicitly to override.

## Decisions (2026-11-29) and what is still open
Recorded as `DECISION` notes in `thresholds.toml`; no `TODO` remains there.
- **Matches engine.py:** T1 same-month redeploy; T1 no step-down; T2 strict comparison and summed shortfall.
- **T3:** all-3-fail halves behind the gate (reviewer may exit, logged); no automatic restore; manual clear at a quarterly rebalance.
- **T4:** ln(1.25) per the PRD (backtest 0.22; Atlas measuring).
- **Staleness:** 5 trading days; T3 455 days (annual) / 120 days (quarterly) after filing; 2 months.
- **T6:** closed (PRD v3).
- **`equity_adjustment_mode = "backtest"`** (Phase 3 decision, matches engine.py). Phase 2 only validates it.
- **T5 funding order** when SGOV plus the most overweight holding fall short: Phase 3 (optimize/transfer.py).
