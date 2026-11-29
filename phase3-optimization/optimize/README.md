# Phase 3: Optimization module (`checker/optimize/`)

This module turns the trigger states from Phase 2 into Section B target weights (PRD §11, Phase 3).
It is pure Python 3 with no dependencies (tests use pytest). It only reads Section A, never trades
there, and never places trades. Phase 4 turns these weights into a trade list.

Run the tests: `cd /workspace/wharton/checker && python3 -m pytest optimize/tests -q`

## Files
| File | Purpose |
|---|---|
| `config.py` | Every constant, each with its source (PRD / optimized-triggers.md / brainstorm / backtest). Override any value by passing `cfg={...}`. |
| `schema.py` | Input `TriggerStates` (+ `T3Name`, `MVInputs`), output `TargetResult`. `TriggerStates.from_dict` accepts JSON. |
| `targets.py` | `build_targets`: T6 glide → T4/T3 cuts → T2 shift → T1 SGOV level. Also `glide_step`, `glide_weights`. |
| `mean_variance.py` | T2 two-asset SPMO/QUAL mean-variance tilt. It is logged only and capped at 10 points. |
| `transfer.py` | T5: `reserve_required`, `path_value`, `project_reserve` (January watch, 2029–2032), `plan_transfer` (January 2033 only). |
| `checks.py` | `check_weights`: weights sum to 100%, no negatives, no leverage, each sleeve name ≤ 3%. |
| `tests/test_optimize.py` | 56 tests. |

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
  t6_step=None|0..9,          # None = derive from as_of
  inputs={...},               # raw trigger values, echoed untouched for the Phase 4 log
)
```
Phase 2 owns all detection and state tracking. If data is stale, Phase 2 must carry the prior state
forward (PRD §6). This module applies the states it receives and never infers them.

## Output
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
- **T6:** the glide starts in 2030 Q4 (step 0 = base) and moves one step per calendar quarter, so 2031 Q1 = 1/9, …, January 2033 = 9/9 = 10/50/5/35 (SPMO/QUAL/Growth/SGOV; the order is confirmed in optimized-triggers.md §1). This matches the backtest's monthly `a=(m−33)/27` at each quarter start. Growth names keep their §2 proportions.
- **T4:** 50% pro-rata trim of the growth sleeve's *current* weight (20% → 10% at base), with the proceeds going to QUAL.
- **T3:** halves the name, proceeds to QUAL. It applies **only if** `fails ≥ 2` **and** `confirmed`. If T3 and T4 both cut a name, the larger cut is applied once.
- **T2:** shifts min(10 pts, SPMO) from SPMO to QUAL. With T4 also active, QUAL reaches 60% at base (optimized-triggers rule 2).
- **T1:** SGOV = **max**(glide SGOV, 35% or 50%), never the sum. SPMO, QUAL and the growth names are scaled pro-rata.
- **T5:** R = $458,112 (the annuity due at 2% computes to 458,111.84). L_t = 300,000·1.07^(t−2027). Watch if FR < 0.95 **and** A·1.05^(2033−t) < R. There is no earmark.

## Assumptions and defaults (flagged for review)
1. **When T1 scales equities.** By default T1 scales equities *after* the T4/T2/T3 point shifts (`t1_scaling="after_shifts"`). This is what `backtest/engine.py` does and what optimized-triggers.md conflict rules 2–3 describe ("QUAL can reach 60% before Trigger 1 scales equities down"), so Phase 5 can reproduce the research numbers. PRD §5 ("4, 2, 3 adjust the equity weights that remain after 6 and 1") could also be read as T1 first; `t1_scaling="before_shifts"` implements that reading.
2. **T4 when the glide is running:** the trim is 50% of the current growth weight, not a fixed 10-point cut.
3. **T3 exit when all 3 tests fail:** optimized-triggers.md says to exit, but the PRD says to halve. The PRD wins, so the default is to halve. Set `t3_cut_fraction` to change this.
4. **MV tilt parameters are not in the PRD.** λ = 4 is from the brainstorm's worked example, which uses made-up inputs. The momentum haircut k is 0. At least 12 monthly observations are required, otherwise the tilt is skipped. Annualization is ×12. The lookback window is the caller's choice. The tilt is clipped to [0, 10 pts]: a suggestion to *add* SPMO is logged as a raw negative value and capped to 0. None of this ever changes the weights.
5. **Glide timing:** the glide step comes from the calendar quarter containing `as_of`. A run on 2030-12-31 is step 0, and a run on 2031-01-02 is step 1. The PRD §7 sample prints "quarter 2 of 9" for a 2031-01-02 run, which counts quarters 1-based (2030 Q4 = quarter 1); this module reports 1 of 9. Phase 2 can pass `t6_step` to override.
6. **T5 funding after SGOV:** the PRD only says "SGOV first". "Then the most overweight holding" comes from optimized-triggers.md. Beyond that, the remainder is taken pro-rata (my default).
7. **The 3% cap applies to sleeve names only.** ETFs (SPMO, QUAL, SGOV) are exempt, per PRD §8.

## Open questions and blockers
- **Waiting on Phase 2 (Nova):** the real state emitter and its config file. Phase 2 should either emit `TriggerStates` (or the same JSON) or tell me its format so I can add an adapter. `config.py` should then read thresholds from Phase 2's single config file (PRD §11 Phase 2).
- Please confirm assumptions 1, 4 and 5 above.
