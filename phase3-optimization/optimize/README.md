# Phase 3: Optimization module (`checker/optimize/`)

This module turns the trigger states from Phase 2 into Section B target weights (PRD §11, Phase 3).
It is pure Python 3 with no dependencies (tests use pytest). It only reads Section A, never trades
there, and never places trades. Phase 4 turns these weights into a trade list.

Run the tests: `cd /workspace/wharton/checker && python3 -m pytest optimize/tests -q`

## Files
| File | Purpose |
|---|---|
| `config.py` | Every constant, each with its source (PRD / optimized-triggers.md / brainstorm / backtest). `get_cfg()` = these defaults, then **`../config/thresholds.toml`** (Phase 2's single config file, read-only, wins when present), then any explicit `cfg={...}` overrides. A broken toml raises an error; it never falls back silently. |
| `adapters.py` | `states_from_engine(EngineResult or EngineState, or their dicts)` reads Phase 2's dates and states and returns `TriggerStates`. `to_phase4_targets(result, transfer_plan)` returns the dict that `recommend/contract.py` `TargetWeights.from_dict` accepts, and `phase4_run_fields(result)` returns `{"run_date": …, "asof_date": …}` (the same field names as `RunInput`). Duck-typed. The only cross-phase import is Nova's NYSE calendar in `dates.py`, which is optional and falls back to weekdays. |
| `dates.py` | The date convention: `resolve_trade_date`, `implied_trade_date`, `to_date`. |
| `schema.py` | Input `TriggerStates` (+ `T3Name`, `MVInputs`), output `TargetResult`. `TriggerStates.from_dict` accepts JSON. |
| `targets.py` | `build_targets`: T6 glide → T4/T3 cuts → T2 shift → T1 SGOV level (default `backtest` order; the `prd_literal` switch runs T1 right after the glide). Also `glide_step(run_date)`, `glide_step_for_asof(asof_date)`, `glide_weights`, `glide_total_steps`. |
| `mean_variance.py` | T2 two-asset SPMO/QUAL mean-variance tilt. It is logged only and capped at 10 points. |
| `transfer.py` | T5: `reserve_required`, `path_value`, `project_reserve` (January watch, 2029–2032), `plan_transfer` (January 2033 only). |
| `checks.py` | `check_weights`: weights sum to 100%, no negatives, no leverage, each sleeve name ≤ 3%. |
| `run_e2e.py` | End-to-end smoke run on real data: Phase 1 `store/` + `snapshots/latest/` → Nova's `evaluate` → `states_from_engine` → `build_targets` → `check_weights`. Run `python3 -m optimize.run_e2e`; it writes `optimize/e2e_run_<asof>.json`. |
| `tests/` | 127 tests; `test_optimize_dates.py` covers the date convention. `test_optimize.py` covers the math. `test_optimize_integration.py` covers the shared toml, Nova's real `EngineState`, and Jimmy's real `RunInput` validation using his fixtures. |

## Interface and ownership (coordinator decision, 2026-11-29)
- **Phase 3 is the single source of Section B target weights.** Every target weight that Phase 4 turns into trades, and that Phase 5/6 report, comes from `build_targets` (plus `plan_transfer` for the T5 dollars). No other phase computes or adjusts target weights. Phase 2's `trigger_engine/resolver.py` only orders and labels fired triggers, and Phase 4's `targets_from_engine_resolution` fallback should not be used for real runs.
- **Phase 2 (trigger engine) emits only trigger states**: fired / not fired / held, tiers, hold windows, T3 review status, and the raw input values. It does **not** build weights.
- **Phase 3 (this module) owns weight construction and conflict resolution** under PRD §5. That covers the glide base, the SGOV max rule, the order of T1 vs T4/T2/T3, the T3/T4 overlap ("larger cut once"), the T5 transfer, and the weight checks. Any resolver logic in `trigger_engine/` should only order or label triggers and should not compute target weights.
- **Phase 4 receives the weights from here** through `to_phase4_targets`.

## Date convention (coordinator decision, 2026-11-29)
| Field | Meaning | Example | Same as |
|---|---|---|---|
| `asof_date` | **Data date**: the month-end or quarter-end close the triggers were computed on | 2030-12-31 | Phase 2 `EngineResult.as_of` / `EngineState.last_as_of`; the date part of Phase 4 `data_timestamp` |
| `run_date` | **Trade date**: the next trading day, when trades are recommended | 2031-01-02 | Phase 4 `RunInput.run_date` |

- **Glide steps are keyed off `asof_date`** as the step for the quarter containing the **next NYSE trading day after `asof_date`** (Nova's `trigger_engine/trading_calendar.next_trading_day`, so Phase 2's `run_date` rule and ours agree), i.e. the quarter the trade happens in. A quarter-end data date therefore gives the **next** quarter's step: asof 2030-12-31 → 2/10 (traded 2031-01-02), and asof 2032-12-31 → 10/10 = 10/50/5/35 (traded January 2033). Every trade date gets exactly the mix it had before this change.
- **Convention check:** `run_date` must be after `asof_date` and in the same quarter as the next trading day after `asof_date`. Otherwise you get a `ValueError` (stale data or a wrong date). This applies to dates read from Phase 2's state too. When only `asof_date` is given, the trade date is the next trading day after it.
- **Why the next trading day and not "+1 day":** for a calendar month-end (Nova's `asof_date`) the two always fall in the same quarter. But Phase 1 and Jimmy's fixtures sometimes date the data on the **last trading day**, e.g. Fri 2029-03-30 traded on Mon 2029-04-02. Literal "+1 day" puts 03-31 in Q1 and would wrongly reject that pair.
- **Holds** (T1 stage, the T2 6-month hold, T4 trim) are Phase 2 state, counted by Nova off the data month (`as_of`). Phase 3 applies them as given.
- **The T5 gate uses the trade date.** The transfer is allowed only when the trade date (`run_date`, or the next trading day after `asof_date`) is in January 2033. The matching data date is normally 2032-12-31, so A₂₀₃₃ = Section A at the start of 2033. Phase 4's contract checks the same `run_date`. `project_reserve(A, year)` takes `year` = the January trade year and A at the prior Dec-31 data date.
- **Deprecated:** `TriggerStates(as_of=…)` still works with its **old meaning, the trade date**. It sets `run_date` and emits a `DeprecationWarning`. `TargetResult.as_of` reads `run_date`. Don't pass Phase 2's `as_of` (a data date) through this alias; use `asof_date` or `states_from_engine`.

| asof_date | run_date | step |
|---|---|---|
| 2030-06-30 | 2030-07-01 | 0 |
| 2030-08-31 | 2030-09-03 | 0 |
| 2030-09-30 | 2030-10-01 | 1 |
| 2030-10-31 | 2030-11-01 | 1 |
| 2030-12-31 | 2031-01-02 | 2 |
| 2031-01-31 | 2031-02-03 | 2 |
| 2031-03-31 | 2031-04-01 | 3 |
| 2031-06-30 | 2031-07-01 | 4 |
| 2031-09-30 | 2031-10-01 | 5 |
| 2031-12-31 | 2032-01-02 | 6 |
| 2032-03-31 | 2032-04-01 | 7 |
| 2032-06-30 | 2032-07-01 | 8 |
| 2032-09-30 | 2032-10-01 | 9 |
| 2032-12-31 | 2033-01-03 | 10 (10/50/5/35) |
| 2033-01-31 | 2033-02-01 | 10 (10/50/5/35) |

(Steps are out of 10 under the default `ten_step`.)

## Input (what Phase 2 is expected to emit)
```python
TriggerStates(
  asof_date=date,             # data date (month-/quarter-end close)      } give one or both;
  run_date=date,              # trade date (next trading day)             } see Date convention
  t1_tier=0|1|2,              # effective T1 state: 0 = none/redeployed, 1 = DD>=10%, 2 = DD>=15%
                              #   (Phase 2 holds the highest tier until the 10-month-MA redeploy)
  t2_active=bool,             # True during the fixed 6-month hold
  t2_mv=MVInputs(spmo=[...], qual=[...], spmo_minus_spx_3m=None),  # trailing MONTHLY total returns, optional
  t3={"NWSA": T3Name(fails=2, confirmed=False), ...},              # growth-sleeve names only
  t4_active=bool,             # True from firing (z>2 & +25%) until z<0.5
  t6_step=None|0..N,          # None = derive from as_of; N = 10 by default (glide_total_steps)
  inputs={...},               # raw trigger values, echoed untouched for the Phase 4 log
)
```
Phase 2 owns all detection and state tracking. If data is stale, Phase 2 must carry the prior state
forward (PRD §6). This module applies the states it receives and never infers them.

## Output
Phase 2 can also pass its `EngineResult` or `EngineState` directly. **`states_from_engine(engine)` reads both dates from Phase 2**:
- `asof_date` comes from `EngineState.asof_date`, falling back to `last_as_of` (or `EngineResult.asof_date` / `as_of`).
- `run_date` comes from `EngineState.run_date` (or `EngineResult.run_date`). Nova's rule is the next NYSE trading day.
- Keyword `asof_date=` / `run_date=` are used only when the state lacks the date, and must agree with it when both are present.
- The 2nd positional `as_of` is **deprecated**. It means the data date, is only a fallback for `asof_date`, and emits a `DeprecationWarning`.
- If no `run_date` is known, the trade date is the next trading day after `asof_date`.
- The **normal path** (a state carrying `asof_date` and `run_date`) emits no warning. Dates that break the convention check raise a `ValueError`.

It also maps the T3 cut `action`:
- `halve` uses the config cut.
- `exit` is a reviewer's choice, allowed only when all 3 tests fail. It cuts 100%, so the name goes to 0 and its weight moves to QUAL (PRD §4 T3, "proceeds into QUAL"). With fewer than 3 failures it raises a `ValueError`, here and in `build_targets`, for any cut deeper than the halving.
- `rereview` adds a note. It maps the T1 stage
(normal/defensive/escalated → 0/1/2), T2/T4 `active`, and the T3 cuts: `confirmed` is applied,
`pending` is reported but not cut, and `rejected` is ignored.

`build_targets(states, cfg=None) -> TargetResult` (`.to_dict()` gives JSON):
- `asof_date`, `run_date`: the data date and the trade date used. `to_phase4_targets` also copies them to `notes["dates"]`.
- `weights`: name-level weights (SPMO, QUAL, SGOV + the 11 sleeve names) that sum to 1
- `sleeves`: SPMO / QUAL / GROWTH / SGOV totals
- `steps`: an ordered audit trail, one entry per trigger (`trigger`, `description`, `weights_after`). Phase 4 can use these for its reason lines.
- `mv_tilt`: the T2 MV log (`status`, `w_spmo_star`, `tilt_raw`, `tilt_capped`, the inputs, `applied: False`), or `None`
- `checks`: `{"ok": bool, "violations": [...]}`. A breach is reported and never silently fixed.
- `notes`: e.g. a T3 name waiting for human confirmation, or the glide SGOV level beating the T1 level

`plan_transfer(run_date, a_value, b_holdings_$, b_targets, asof_date=None)` (run_date may be None if asof_date is given) returns the transfer amount
`T = min(max(0, R − A), B)` and the sales by holding. SGOV is sold first, then the most overweight
holdings against `b_targets` at the post-transfer value, then the rest pro-rata. It also returns
A/B before and after, `fully_funded`, and `uncovered`. It raises an error unless the trade date is in January 2033
(PRD §8: no withdrawals before 2033). The result carries `run_date` and `asof_date`.

## Rules implemented (and their sources)
- **Base** 35/40/20/5 with the name weights from PRD §2.
- **T6:** linear quarterly steps from 35/40/20/5 to 10/50/5/35 (SPMO/QUAL/Growth/SGOV; the order is confirmed in optimized-triggers.md §1). Growth names keep their §2 proportions. See assumption 2 for how steps are counted.
- **T1:** SGOV = **max**(glide SGOV, 35% or 50%), never the sum. SPMO, QUAL and the growth names are scaled pro-rata.
- **T4:** 50% pro-rata trim of the growth sleeve's *current* weight (20% → 10% at base), with the proceeds going to QUAL.
- **T3:** halves the name, proceeds to QUAL. It applies **only if** `fails ≥ 2` **and** `confirmed`. If T3 and T4 both cut a name, the larger cut is applied once.
- **T2:** shifts min(10 pts, SPMO) from SPMO to QUAL. With T4, QUAL reaches 40+10+10 = 60% at base before T1. The MV tilt is logged only.
- **T5:** R = $458,112 (the annuity due at 2% computes to 458,111.84). L_t = 300,000·1.07^(t−2027). Watch if FR < 0.95 **and** A·1.05^(2033−t) < R. There is no earmark. The transfer is allowed only in January 2033.
- **Checks:** weights sum to 1 (tolerance 1e-9), each weight is in [0, 1], and each sleeve name is ≤ 3%. A breach is reported in `checks` and never auto-fixed.

## Assumptions and defaults (flagged for review)
1. **When T1 applies relative to T4/T2/T3** (`equity_adjustment_mode`). **Decision (coordinator, 2026-11-29): default `backtest`**, i.e. whatever `/workspace/wharton/backtest/engine.py` does, so Phase 5 reproduces the research numbers.
   - **What the engine does:** `run()` builds `tw = glide(i)`, then the T4 trim (`tw[2]` to QUAL), then the T2 shift (`tw[0]` to QUAL), and **last** T1 defend: `c = max(tw[3], tier SGOV)`, then `tw[:3] = eq * (1 − c) / eq.sum()`. So T1 scales the already-shifted equities. This also matches optimized-triggers.md conflict rule 2 ("QUAL can reach 60% before Trigger 1 scales equities down").
   - **Switch `prd_literal`:** T6, then T1, then the T4/T2/T3 shifts on the remaining equities (PRD §5 wording).
   - **Only T2 + T1 together differ.** At base with T2 and tier 1, `backtest` gives SPMO 17.11 / QUAL 34.21 / growth 13.68 / SGOV 35, and `prd_literal` gives SPMO 13.95 / QUAL 37.37 / growth 13.68 / SGOV 35.
   - **Phase 3 owns this choice**, so `config/thresholds.toml` `[resolver].equity_adjustment_mode` (currently `"prd_literal"`) is no longer applied. It is read for information only, and a note is added when it disagrees on a T1 + T2 run.
   - None of Jimmy's 8 fixtures has T1 and T2 active together. All 8 are reproduced exactly in both modes (`test_all_phase4_fixtures_reproduced`).
2. **How glide steps are counted** (`t6_convention`). Coordinator decision: the default lands the end mix in **January 2033** (PRD §4 T6, research §3d), and Q4 2030 is the first move.
   - Default `ten_step`: 10 quarterly steps, each 1/10 of the base→end gap (SGOV +3.0, QUAL +1.0, SPMO −2.5 and growth −1.5 points per quarter). 2030 Q4 = 1/10, 2031 Q1 = 2/10, …, 2032 Q4 = 9/10, January 2033 = 10/10.
   - Switch `nine_step_ends_q4_2032` (formerly `prd_sample`): 9 steps of 1/9. 2030 Q4 = 1/9, …, 2032 Q4 = 9/9. This matches the old PRD §7 sample text and Jimmy's current fixture.
   - Switch `backtest`: 9 steps of 1/9. 2030 Q4 = 0 (no move), 2031 Q1 = 1/9, …, January 2033 = 9/9. This equals `a=(m−33)/27` in `results2.py`/`mc_t5.py` at each quarter start. **Phase 5 probably needs it to reproduce the research figures.**
   - The old name `prd_sample` now raises an error that names its replacement. The step comes from the calendar quarter containing `as_of`; Phase 2 can override it with `t6_step` (0..N).

   | Quarter start | Step | SGOV | QUAL | SPMO | Growth |
   |---|---|---|---|---|---|
   | ≤ 2030-07-01 | 0/10 | 5.0% | 40.0% | 35.0% | 20.0% |
   | 2030-10-01 | 1/10 | 8.0% | 41.0% | 32.5% | 18.5% |
   | 2031-01-01 | 2/10 | 11.0% | 42.0% | 30.0% | 17.0% |
   | 2031-04-01 | 3/10 | 14.0% | 43.0% | 27.5% | 15.5% |
   | 2031-07-01 | 4/10 | 17.0% | 44.0% | 25.0% | 14.0% |
   | 2031-10-01 | 5/10 | 20.0% | 45.0% | 22.5% | 12.5% |
   | 2032-01-01 | 6/10 | 23.0% | 46.0% | 20.0% | 11.0% |
   | 2032-04-01 | 7/10 | 26.0% | 47.0% | 17.5% | 9.5% |
   | 2032-07-01 | 8/10 | 29.0% | 48.0% | 15.0% | 8.0% |
   | 2032-10-01 | 9/10 | 32.0% | 49.0% | 12.5% | 6.5% |
   | 2033-01-01 onward | 10/10 | 35.0% | 50.0% | 10.0% | 5.0% |

   These are glide-only weights, before any T1/T4/T2/T3 adjustment.
3. **T4 while the glide is running:** the trim is 50% of the current growth weight, not a fixed 10-point cut.
4. **T3 when all 3 tests fail:** optimized-triggers.md says to exit, but the PRD says to halve. The PRD wins, and this matches thresholds.toml `cut_fraction_all_three_fail = 0.5`.
5. **MV tilt parameters are not in the PRD.**
   - λ = 4 and the 12-month minimum come from the brainstorm's worked example (`rebalancing-checker-brainstorm.md`, Trigger 2), which uses made-up inputs. **The coordinator approved both on 2026-11-29.** Below 12 monthly observations, the tilt is skipped.
   - The momentum haircut k is 0. Returns are annualized ×12. The lookback window is the caller's choice.
   - The tilt is clipped to [0, 10 pts]. A suggestion to *add* SPMO is logged as a raw negative value and capped to 0.
   - It never changes the weights.
6. **T5 funding after SGOV:** the PRD only says "SGOV first". "Then the most overweight holding" comes from optimized-triggers.md, with overweight measured in dollars against the target at the post-transfer value B − T. Uninvested cash can be passed as a `CASH` holding: it has a 0% target, so it is used right after SGOV. Anything still needed after that is taken pro-rata (my default).
7. **The 3% cap applies to sleeve names only.** ETFs are exempt, per PRD §8.

## End-to-end run on real data (2026-11-29, 12:20 PT)
`python3 -m optimize.run_e2e`: Phase 1 store (latest complete month 2026-10), Phase 1 model holdings from `snapshots/latest/holdings.csv` (dated 2026-11-27; Section A total $300,000), Nova's engine, then this module.
- **Dates:** asof_date 2026-10-31, run_date 2026-11-02 (Nova's next trading day). Glide step 0 (the glide starts in Q4 2030).
- **Triggers:**
  - Nothing fired.
  - T1 not fired: the S&P is 3.1% below its 52-week high and above its 10-month MA.
  - T2 not fired: SPMO trailed in 2 of the last 3 months.
  - T3 skipped as stale: Phase 1 gives no filing dates, so period ends are more than 120 days old.
  - T4 not fired: z = 1.13 (needs > 2), 12-month change −1.5%.
  - T5 and T6 not scheduled.
- **Targets:** the PRD §2 base, SPMO 35 / QUAL 40 / growth 20 / SGOV 5, with the name weights unchanged. **The weight checks pass.**
- Earlier runs: at about 12:16, T4 was skipped (z missing). At about 12:13, before Nova added the T3 staleness rule, had T3 `pending_review` for NWSA and SHOP (2 of 3 failed). Phase 3 correctly did not cut them, because no person had confirmed them.

## Open items
- **Phase 2 T6 step label is off by one at quarter-ends.** `trigger_engine/rules.py` `glide_progress(asof_date)` uses the quarter that *contains* the data date, so it reports one step less than the quarter the trade happens in. For example, asof 2030-12-31 gives 1 there and 2 here; asof 2032-12-31 gives 9 there and 10 here. Month-end runs inside a quarter agree (asof 2031-01-31 gives 2 in both). Nova's README says it matches `optimize.targets.glide_step`, but that function takes the **trade** date. The fix is `glide_progress(run_date)` (the next trading day), equal to `optimize.glide_step_for_asof(asof_date)`. Weights are unaffected because they come from here; only Phase 2's T6 reason text and logged step differ.
- **`tests/test_state.py:55`** (Nova's) still calls `states_from_engine(state, date)` positionally and triggers the deprecation warning. It still works.
- **`config/thresholds.toml` `[resolver].equity_adjustment_mode = "prd_literal"`** (Nova's file) now disagrees with the Phase 3 default and is ignored. Nova should set it to `"backtest"` or drop it.
- For Phase 5: the T1 order already matches the research engine. Also consider `t6_convention = "backtest"`, because the research glide is monthly (`a=(m−33)/27`).
