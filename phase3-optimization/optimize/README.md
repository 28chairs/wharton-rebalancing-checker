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
| `targets.py` | `build_targets`: T6 glide → T4/T3 cuts → T2 shift → T1 SGOV level (default `backtest` order; the `prd_literal` switch runs T1 right after the glide). Also `glide_fraction(asof_date, run_date)` (the T6 position actually applied), `glide_weights_at(fraction)`, `research_fraction(m)`, and the calendar label `glide_step(run_date)`, `glide_step_for_asof(asof_date)`, `glide_weights`, `glide_total_steps`. |
| `mean_variance.py` | T2 two-asset SPMO/QUAL mean-variance tilt. It is logged only and capped at 10 points. |
| `transfer.py` | T5: `reserve_required`, `path_value`, `project_reserve` (January watch, 2029–2032), `plan_transfer` (January 2033 only). |
| `checks.py` | `check_weights`: weights sum to 100%, no negatives, no leverage, each sleeve name ≤ 3%. |
| `run_e2e.py` | End-to-end smoke run on real data: Phase 1 `store/` + `snapshots/latest/` → Nova's `evaluate` → `states_from_engine` → `build_targets` → `check_weights`. Run `python3 -m optimize.run_e2e`; it writes `optimize/e2e_run_<asof>.json`. |
| `tests/` | 139 tests; `test_optimize_dates.py` covers the date convention. `test_optimize.py` covers the math. `test_optimize_integration.py` covers the shared toml, Nova's real `EngineState`, and Jimmy's real `RunInput` validation using his fixtures. |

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

- **The glide quarter label** ("quarter X of 10", the field Phase 4 reads) is the quarter containing the **next NYSE trading day after `asof_date`** (Nova's `trigger_engine/trading_calendar.next_trading_day`, so Phase 2's `run_date` rule and ours agree), i.e. the quarter the trade happens in. A quarter-end data date therefore gives the **next** quarter's label: asof 2030-12-31 → quarter 2 of 10 (traded 2031-01-02), and asof 2032-12-31 → quarter 10 of 10 (traded January 2033). **The glide fraction** in the default `research_monthly` mode is evaluated at the quarter-end **data month**, not the trade quarter. See assumption 2 and the fraction table there.
- **Convention check:** `run_date` must be after `asof_date` and in the same quarter as the next trading day after `asof_date`. Otherwise you get a `ValueError` (stale data or a wrong date). This applies to dates read from Phase 2's state too. When only `asof_date` is given, the trade date is the next trading day after it.
- **Why the next trading day and not "+1 day":** for a calendar month-end (Nova's `asof_date`) the two always fall in the same quarter. But Phase 1 and Jimmy's fixtures sometimes date the data on the **last trading day**, e.g. Fri 2029-03-30 traded on Mon 2029-04-02. Literal "+1 day" puts 03-31 in Q1 and would wrongly reject that pair.
- **Holds** (T1 stage, the T2 6-month hold, T4 trim) are Phase 2 state, counted by Nova off the data month (`as_of`). Phase 3 applies them as given.
- **The T5 gate uses the trade date.** The transfer is allowed only when the trade date (`run_date`, or the next trading day after `asof_date`) is in January 2033. The matching data date is normally 2032-12-31, so A₂₀₃₃ = Section A at the start of 2033. Phase 4's contract checks the same `run_date`. `project_reserve(A, year)` takes `year` = the January trade year and A at the prior Dec-31 data date.
- **Deprecated:** `TriggerStates(as_of=…)` still works with its **old meaning, the trade date**. It sets `run_date` and emits a `DeprecationWarning`. `TargetResult.as_of` reads `run_date`. Don't pass Phase 2's `as_of` (a data date) through this alias; use `asof_date` or `states_from_engine`.

| asof_date | run_date | label | research_monthly fraction (default) | quarterly_steps fraction |
|---|---|---|---|---|
| 2030-06-30 | 2030-07-01 | 0 | 0 | 0 |
| 2030-08-31 | 2030-09-03 | 0 | 0 | 0 |
| 2030-09-30 | 2030-10-01 | 1 | 0 (m = 32) | 1/10 |
| 2030-10-31 | 2030-11-01 | 1 | 0 (off-cycle: keeps Sep 2030) | 1/10 |
| 2030-12-31 | 2031-01-02 | 2 | 2/27 | 2/10 |
| 2031-01-31 | 2031-02-03 | 2 | 2/27 (off-cycle: keeps Dec 2030) | 2/10 |
| 2032-12-31 | 2033-01-03 | 10 | 26/27 | 10/10 |
| 2033-01-31 | 2033-02-01 | 10 | 26/27 (keeps Dec 2032) | 10/10 |
| 2033-03-31 | 2033-04-01 | 10 | 1 | 10/10 |

(The full quarter-end table is in assumption 2.)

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
  t6_step=None|0..N,          # quarterly modes only: explicit step; raises in research_monthly
  t6_fraction=None|0..1,      # explicit glide fraction (any mode); None = derive from the dates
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
- **T6:** linear glide from 35/40/20/5 to 10/50/5/35, at the research's monthly fraction by default (SPMO/QUAL/Growth/SGOV; the order is confirmed in optimized-triggers.md §1). Growth names keep their §2 proportions. See assumption 2 for the formula and modes. `TargetResult.glide` = {mode, fraction, quarter, of, m, evaluated_month, source}.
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
2. **Glide mode** (`glide_mode`). **Decision (coordinator, 2026-11-29 12:23, after Phase 5 `validation/VARIANCE.md` root cause B): default `research_monthly`** so Phase 5 reproduces the research glide (§3d rolling windows, §3e T5 Monte Carlo).
   - **Formula:** a = clip((m − 33) / 27, 0, 1), where m counts months since **January 2028** (month 0 = 2028-01, the Section B deposit). Month 33 = Oct 2030 (the T6 start). Month 60 = Jan 2033 (the T6 end). Sources: `backtest/results2.py` `glide_fn` uses `a = (i − sm)/(60 − sm)` with `sm = 33`, where `i` is the month index of a 60-month window starting at month 0; `mc_t5.py` uses `bw(m)`, "B month 0..59; glide start month 33". In code: start and end months are derived from `t6_start`/`t6_end`, so the toml dates and Atlas's glide variants still apply.
   - **Evaluation date (matches engine.py):** `run()` computes `tw = glide(i)` at the **close of month i** and rebalances at that same close when `per.month in (3, 6, 9, 12)`. The quarter-end rebalances are therefore at m = 35, 38, …, 59, i.e. the Dec/Mar/Jun/Sep closes. Here m is the latest quarter-end month on or before `asof_date` (the data date). The checker's trade on `run_date`, the next trading day, gets that value. With only a `run_date`, the data month is the month before it.
   - **Quarter-end only:** an off-cycle run (a non-quarter-end `asof_date`, e.g. a T1 event at the end of January) keeps the last quarter-end value. This is a deliberate difference from engine.py, which uses `glide(i)` for the event month too, so up to 2/27 more. Per the coordinator, the checker trades the glide quarterly.
   - **January 2033 is NOT exactly 10/50/5/35 under the research formula.** The Jan 2033 trade follows the Dec 2032 close, m = 59, so a = 26/27 = 0.9630. That gives SPMO 10.93 / QUAL 49.63 / growth 5.56 / SGOV 33.89. The research reaches a = 1 only at m = 60 (the Jan 2033 close), which its 60-month windows (months 0–59) never trade. So the research itself never holds the full end mix either. **Decision (coordinator, 2026-11-29 12:35): option (a). The January 2033 trade stays at 26/27, unforced**, which matches the research exactly. `build_targets` adds a note ("end mix 10/50/5/35 not fully reached"), and the full mix arrives with the next quarter-end trade (asof 2033-03-31). The options considered were:
     - (a) accept 26/27, which matches the research exactly (**chosen**);
     - (b) switch `t6_research_eval = "trade_month"`: m = the trade quarter's first month, so Jan 2033 → m = 60 → exactly 1.0, but every trade runs 1/27 ahead of the research (Jan 2031 = 3/27);
     - (c) `glide_mode = "quarterly_steps"`.
   - **Switch `quarterly_steps`** (was `t6_convention = "ten_step"`): 10 equal steps, 2030Q4 = 1/10 … Jan 2033 = 10/10 exactly.
   - **Switch `quarterly_steps_ends_q4_2032`** (was `nine_step_ends_q4_2032`, earlier `prd_sample`): 9 steps, end mix in 2032Q4.
   - **Removed:** `t6_convention = "backtest"` (k/9 at quarter starts), because it lagged the research by two months (VARIANCE.md). The key `t6_convention` and every old value raise a `ValueError` that names the replacement.
   - **Phase 4 field:** `glide_step` keeps `{"quarter", "of"}` as the calendar label (2031-01-02 = quarter 2 of 10 in every mode, matching Jimmy's `expected_glide_step`). It adds `"fraction"`, `"mode"` and, in research mode, `"research_month"` and `"evaluated_month"`. Phase 4 should show the fraction, because "quarter 2 of 10" no longer means 2/10.

   Every quarter-end trade, Q3 2030 to Jan 2033 (glide-only weights, before T1/T4/T2/T3):

   | asof (data) | run (trade) | m | research_monthly a | SPMO / QUAL / growth / SGOV % | quarterly_steps a | trade_month switch a |
   |---|---|---|---|---|---|---|
   | 2030-06-30 | 2030-07-01 | 29 | 0 | 35.00 / 40.00 / 20.00 / 5.00 | 0 | 0 |
   | 2030-09-30 | 2030-10-01 | 32 | 0 | 35.00 / 40.00 / 20.00 / 5.00 | 0.10 | 0 |
   | 2030-12-31 | 2031-01-02 | 35 | 2/27 = 0.0741 | 33.15 / 40.74 / 18.89 / 7.22 | 0.20 | 0.1111 |
   | 2031-03-31 | 2031-04-01 | 38 | 5/27 = 0.1852 | 30.37 / 41.85 / 17.22 / 10.56 | 0.30 | 0.2222 |
   | 2031-06-30 | 2031-07-01 | 41 | 8/27 = 0.2963 | 27.59 / 42.96 / 15.56 / 13.89 | 0.40 | 0.3333 |
   | 2031-09-30 | 2031-10-01 | 44 | 11/27 = 0.4074 | 24.81 / 44.07 / 13.89 / 17.22 | 0.50 | 0.4444 |
   | 2031-12-31 | 2032-01-02 | 47 | 14/27 = 0.5185 | 22.04 / 45.19 / 12.22 / 20.56 | 0.60 | 0.5556 |
   | 2032-03-31 | 2032-04-01 | 50 | 17/27 = 0.6296 | 19.26 / 46.30 / 10.56 / 23.89 | 0.70 | 0.6667 |
   | 2032-06-30 | 2032-07-01 | 53 | 20/27 = 0.7407 | 16.48 / 47.41 / 8.89 / 27.22 | 0.80 | 0.7778 |
   | 2032-09-30 | 2032-10-01 | 56 | 23/27 = 0.8519 | 13.70 / 48.52 / 7.22 / 30.56 | 0.90 | 0.8889 |
   | 2032-12-31 | 2033-01-03 | 59 | 26/27 = 0.9630 | 10.93 / 49.63 / 5.56 / 33.89 | 1.00 | 1.0000 |
   | 2033-03-31 | 2033-04-01 | 62 | 1 | 10.00 / 50.00 / 5.00 / 35.00 | 1.00 | 1.0000 |

   **Jimmy's fixtures that changed under the new default.** He regenerated all 8 at 12:35 with `build_targets` → `to_phase4_targets` in research_monthly. `test_all_phase4_fixtures_reproduced` now requires research_monthly to match his files exactly. Under `quarterly_steps` it checks our own `QS_EXPECTED` table in the test code instead. Old (quarterly) → new (research) values (none has T1 and T2 together):
   - `quarterly_t6_t2.json` (asof 2030-12-31, run 2031-01-02, T2): SPMO 20.00 → 23.15, QUAL 52.00 → 50.74, SGOV 11.00 → 7.22, growth 17.00 → 18.89 (MSFT 2.55 → 2.833, AVGO/TSM/ADBE 2.125 → 2.361, ANET 1.70 → 1.889, NWSA/ADSK/SHOP 1.275 → 1.417, FIG/SCHL/DUOL 0.85 → 0.944). Base (pre-T2) 30/42/17/11 → 33.15/40.74/18.89/7.22.
   - `monthly_active_hold.json` (asof 2031-02-28, run 2031-03-03, T2): the same weights as above (off-cycle, keeps the Dec 2030 value).
   - `jan2033_t5_transfer.json` (asof 2032-12-31, run 2033-01-03): 10/50/5/35 → SPMO 10.93, QUAL 49.63, growth 5.56, SGOV 33.89 (MSFT 0.75 → 0.833, AVGO/TSM/ADBE 0.625 → 0.694, ANET 0.50 → 0.556, NWSA/ADSK/SHOP 0.375 → 0.417, FIG/SCHL/DUOL 0.25 → 0.278). The transfer amount itself does not depend on the weights; the SGOV-first funding amount available changes with SGOV.
   - `glide_step` in all three gains `fraction` (quarter/of unchanged). Jimmy's contract accepts our targets with no warnings.

3. **T4 while the glide is running:** the trim is 50% of the current growth weight, not a fixed 10-point cut.
4. **T3 when all 3 tests fail:** optimized-triggers.md says to exit, but the PRD says to halve. The PRD wins, and this matches thresholds.toml `cut_fraction_all_three_fail = 0.5`.
5. **MV tilt parameters are not in the PRD.**
   - λ = 4 and the 12-month minimum come from the brainstorm's worked example (`rebalancing-checker-brainstorm.md`, Trigger 2), which uses made-up inputs. **The coordinator approved both on 2026-11-29.** Below 12 monthly observations, the tilt is skipped.
   - The momentum haircut k is 0. Returns are annualized ×12. The lookback window is the caller's choice.
   - The tilt is clipped to [0, 10 pts]. A suggestion to *add* SPMO is logged as a raw negative value and capped to 0.
   - It never changes the weights.
6. **T5 funding after SGOV:** the PRD only says "SGOV first". "Then the most overweight holding" comes from optimized-triggers.md, with overweight measured in dollars against the target at the post-transfer value B − T. Uninvested cash can be passed as a `CASH` holding: it has a 0% target, so it is used right after SGOV. Anything still needed after that is taken pro-rata (my default).
7. **The 3% cap applies to sleeve names only.** ETFs are exempt, per PRD §8.

## End-to-end run on real data (2026-11-29, 12:27 PT)
`python3 -m optimize.run_e2e`: Phase 1 store (latest complete month 2026-10), Phase 1 model holdings from `snapshots/latest/holdings.csv` (dated 2026-11-27; Section A total $300,000), Nova's engine, then this module. Inputs: `t3_inputs.csv` now has EDGAR filing dates (Ling Long, 12:23), and `thresholds.toml` has the split T3 staleness: 455 days annual, 120 days quarterly (Nova, 12:23).
- **Dates:** asof_date 2026-10-31, run_date 2026-11-02. Glide: research_monthly, m = −16 (evaluated 2026-09), fraction 0.
- **Triggers:**
  - Nothing fired.
  - T1 not fired: 3.1% below the 52-week high, above the 10-month MA.
  - T2 not fired: SPMO trailed in 2 of 3 months.
  - T4 not fired: z = 1.13, 12-month change −1.5%.
  - T5 and T6 not scheduled.
  - **T3 now evaluates:** `pending_review`. On annual 10-K figures, NWSA (FY to 2026-06-30, filed 2026-08-07) fails 2 of 3 (EPS −50.2%, ROE −6.7 pts; debt/EBITDA improved). SHOP (FY 2025, filed 2026-02-11) fails 2 of 3 (EPS −39.5%, ROE −8.3 pts). The proposed action is halve.
  - Not evaluable: ANET debt/EBITDA, FIG EPS and debt/EBITDA, SCHL EPS.
  - The quarterly 10-Q rows were filed after the data date (11-03/11-05), so they are not used for this run.
- **Targets:** NWSA and SHOP are **not cut**, because no person has confirmed them (PRD §4 T3 gate); a note is logged for each. The result is the PRD §2 base, SPMO 35 / QUAL 40 / growth 20 / SGOV 5. **The weight checks pass.**

## Open items
- **Phase 4 (Jimmy):** fixtures regenerated to research_monthly (12:35) and matched. His reason text "glide step X of 10" should use `glide_step.fraction`.
- **Phase 2 (Nova):** `glide_progress` is now keyed off the trade date and matches our label. Its T6 reason text says "step X of 10", which in research_monthly is not the fraction applied. `[t6] step_convention = "ten_step"` is not read by Phase 3.
- **Phase 5 (Atlas):** `validation/harness/checker_adapter.py` passes `t6_convention`, which now raises with the new name. It also passes `t6_step` from `glide_step`, which raises in research_monthly. It should pass nothing (dates) or `t6_fraction`. `glide_weights(m)` for the MC can use `research_fraction(m)`.
- Off-cycle runs keep the last quarter-end glide value; engine.py would use that month's value (up to 2/27 more).
