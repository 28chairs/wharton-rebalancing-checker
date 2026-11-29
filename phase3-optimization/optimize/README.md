# Phase 3: Optimization module (`checker/optimize/`)

This module turns the trigger states from Phase 2 into Section B target weights (PRD §11, Phase 3).
It is pure Python 3 with no dependencies (tests use pytest). It only reads Section A, never trades
there, and never places trades. Phase 4 turns these weights into a trade list.

Run the tests: `cd /workspace/wharton/checker && python3 -m pytest optimize/tests -q`

## Files
| File | Purpose |
|---|---|
| `config.py` | Every constant, each with its source (PRD / optimized-triggers.md / brainstorm / backtest). `get_cfg()` = these defaults, then **`../config/thresholds.toml`** (Phase 2's single config file, read-only, wins when present), then any explicit `cfg={...}` overrides. A broken toml raises an error; it never falls back silently. |
| `adapters.py` | `states_from_engine(EngineState or its dict, as_of)` takes Phase 2 state and returns `TriggerStates`. `to_phase4_targets(result, transfer_plan)` returns the dict that `recommend/contract.py` `TargetWeights.from_dict` accepts. Duck-typed, so nothing is imported from the other phases. |
| `schema.py` | Input `TriggerStates` (+ `T3Name`, `MVInputs`), output `TargetResult`. `TriggerStates.from_dict` accepts JSON. |
| `targets.py` | `build_targets`: T6 glide → T1 SGOV level → T4/T3 cuts → T2 shift (default; the `backtest` switch runs T1 last). Also `glide_step`, `glide_weights`, `glide_total_steps`. |
| `mean_variance.py` | T2 two-asset SPMO/QUAL mean-variance tilt. It is logged only and capped at 10 points. |
| `transfer.py` | T5: `reserve_required`, `path_value`, `project_reserve` (January watch, 2029–2032), `plan_transfer` (January 2033 only). |
| `checks.py` | `check_weights`: weights sum to 100%, no negatives, no leverage, each sleeve name ≤ 3%. |
| `tests/` | 88 tests plus 1 expected failure (see Open items). `test_optimize.py` covers the math. `test_integration.py` covers the shared toml, Nova's real `EngineState`, and Jimmy's real `RunInput` validation using his fixtures. |

## Interface and ownership (coordinator decision, 2026-11-29)
- **Phase 2 (trigger engine) emits only trigger states**: fired / not fired / held, tiers, hold windows, T3 review status, and the raw input values. It does **not** build weights.
- **Phase 3 (this module) owns weight construction and conflict resolution** under PRD §5. That covers the glide base, the SGOV max rule, the order of T1 vs T4/T2/T3, the T3/T4 overlap ("larger cut once"), the T5 transfer, and the weight checks. Any resolver logic in `trigger_engine/` should only order or label triggers and should not compute target weights.
- **Phase 4 receives the weights from here** through `to_phase4_targets`.

## Input (what Phase 2 is expected to emit)
```python
TriggerStates(
  as_of=date,                 # run date; T5 and T6 are calendar rules derived from it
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
Phase 2 can also emit its `EngineState` directly. `states_from_engine` maps the T1 stage
(normal/defensive/escalated → 0/1/2), T2/T4 `active`, and the T3 cuts: `confirmed` is applied,
`pending` is reported but not cut, and `rejected` is ignored.

`build_targets(states, cfg=None) -> TargetResult` (`.to_dict()` gives JSON):
- `weights`: name-level weights (SPMO, QUAL, SGOV + the 11 sleeve names) that sum to 1
- `sleeves`: SPMO / QUAL / GROWTH / SGOV totals
- `steps`: an ordered audit trail, one entry per trigger (`trigger`, `description`, `weights_after`). Phase 4 can use these for its reason lines.
- `mv_tilt`: the T2 MV log (`status`, `w_spmo_star`, `tilt_raw`, `tilt_capped`, the inputs, `applied: False`), or `None`
- `checks`: `{"ok": bool, "violations": [...]}`. A breach is reported and never silently fixed.
- `notes`: e.g. a T3 name waiting for human confirmation, or the glide SGOV level beating the T1 level

`plan_transfer(as_of, a_value, b_holdings_$, b_targets)` returns the transfer amount
`T = min(max(0, R − A), B)` and the sales by holding. SGOV is sold first, then the most overweight
holdings against `b_targets` at the post-transfer value, then the rest pro-rata. It also returns
A/B before and after, `fully_funded`, and `uncovered`. It raises an error outside January 2033
(PRD §8: no withdrawals before 2033).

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
1. **When T1 applies relative to T4/T2/T3** (`equity_adjustment_mode`, read from thresholds.toml `[resolver]`). *Decided by the coordinator: keep the default and keep the switch.*
   - Default `prd_literal`: T6, then T1, then the T4/T2/T3 point shifts on the remaining equities (PRD §5 wording; also Nova's default).
   - `backtest`: shifts first, then T1 scales them. This is `backtest/engine.py` and optimized-triggers.md rule 2 ("QUAL can reach 60% before Trigger 1 scales equities down"). **Phase 5 probably needs `backtest` to reproduce the research Sharpe and drawdown figures.**
   - Only T2's result differs between the two modes.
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

## Open items
- **Jimmy's fixture `recommend/tests/fixtures/quarterly_t6_t2.json`** still uses the old 9-step glide (2/9 at 2031-01-02). `test_phase4_fixture_matches_new_default_glide` is marked as an expected failure until he updates it. The new values for 2031-01-02 with T2 active are `EXPECTED_2031_01_02_T2` in `tests/test_integration.py`, and `glide_step` is `{"quarter": 2, "of": 10}`.
- The PRD §7 sample ("quarter 2 of 9") is being corrected by the coordinator. Under the new default it reads "quarter 2 of 10".
- For Phase 5: decide whether to run with `{"equity_adjustment_mode": "backtest", "t6_convention": "backtest"}` to match the research engine.
- The real end-to-end run is still blocked on Phase 2's rule functions, which turn Phase 1 data into `EngineState`. The adapters are tested against Nova's current `trigger_engine/state.py`.
