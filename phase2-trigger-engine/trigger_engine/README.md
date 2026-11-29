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
| `../config/thresholds.toml` | the single config file: every threshold, window, date and step count (shared; Phase 3 reads it too) |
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
- **T1**: fires on drawdown ≥ 10% (inclusive), using `t1_sp500_dd` as a positive decimal or else 1 − close/52w high. Escalates at ≥ 15%. Redeploys on the first month-end close strictly above the 10-month MA (`t1_sma10`). States: normal → defensive → escalated → normal.
- **T2**: fires when SPMO trails the S&P 500 in each of the last 3 months and the total shortfall is ≥ 1.5% (inclusive). It then holds for 6 months: if it fires in 2029-01, it ends at the 2029-07 run. There is no early exit and no re-fire during the hold, and it retests the month after.
- **T3**: uses **annual fiscal-year figures, latest FY vs prior FY** (`basis=annual`). Quarterly YoY rows are logged as an *early warning only* and never fire. A test fails on EPS < −10%, ROE < −3 pts, or Debt/EBITDA > +0.5× (all strict). Negative or zero prior EPS makes the EPS test **not evaluable**, and so does a missing debt line or EBITDA ≤ 0 for Debt/EBITDA (e.g. ANET). A name fires only with **2 failures among the tests that can be evaluated**, and every not-evaluable test is logged with its cause. A fired name is `pending` until a person confirms there is no one-time item (`t3_reviews`). A cut stays until new annual data shows fewer than 2 evaluable failures.
- **T4**: fires when z > 2 and the 12-month log change `t4_relpb_d12` > ln(1 + 0.25) = 0.2231 (both strict, threshold derived from config). It restores when z < 0.5 (strict). It uses French months only and never the nowcast columns.
- **T5**: each January from 2029 to 2032, flags *watch* if A < 95% of 300,000·1.07^(t−2027) **and** A·1.05^(2033−t) < $458,112 (both strict). In January 2033 it reports the shortfall and min(shortfall, Section B) in dollars. Funding and books belong to Phase 3.
- **T6**: reports "step n of 10" for the calendar quarter containing asof_date (`ten_step`, same as `optimize.targets.glide_step`). Q4 2030 is step 1 and January 2033 is step 10. Before Q4 2030 it is `not_scheduled` with 0 of 10.
- **month_complete=False** (Phase 1 current month): no rule is evaluated and state is unchanged.
- **Missing or stale input**: the trigger is skipped with a reason and its state is left unchanged.

## Dates
`asof_date` = `CheckerInputs.as_of`, the calendar month-end of the data month (quarter-end on quarterly runs).
`run_date` = `CheckerInputs.run_date` if supplied. Otherwise it is the **next NYSE trading day** after asof_date,
from a weekday-plus-holidays rule in `trading_calendar.py`: weekends, plus New Year's, MLK, Presidents', Good Friday,
Memorial, Juneteenth, July 4, Labor, Thanksgiving and Christmas, with Saturday holidays observed Friday and Sunday
holidays Monday, and no Friday close for a Saturday New Year's. For example, 2030-12-31 gives 2031-01-02.
Unscheduled closures aren't known in advance, so pass run_date explicitly to override.

## Open questions (marked `TODO(open-question)` in thresholds.toml)
1. T1 same-month redeploy: default true, to match the backtest.
2. T1 step-down from 50% to 35% before the redeploy: default no, to match the backtest.
3. T2 "total shortfall" is the sum of monthly differences (backtest), not compounded.
4. T2 boundary: the PRD says "at least 1.5%" (inclusive), but the backtest used strict.
5. T3 when all 3 tests fail: the PRD says halve and optimized-triggers says exit. Phase 3 sizes it.
6. T3 restore rule is not in the PRD. The cut is held until new annual data shows fewer than 2 evaluable fails.
7. T4: the backtest used a log change > 0.22, but Phase 2 uses ln(1.25) = 0.2231 per the PRD. Phase 5 should note the gap.
8. Staleness window in days is not in the PRD, so `max_input_age_days` is unset.
9. Phase 3 `equity_adjustment_mode` (prd_literal vs backtest) is still flagged. Phase 2 only stores it.
10. T6: the PRD §7 sample says "quarter 2 of 9", while the coordinator's ten_step gives "2 of 10".
