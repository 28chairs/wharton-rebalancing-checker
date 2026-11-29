# PRD: Automated Rebalancing Checker, Section B

**Client:** Laura Gao · **Team:** Wharton Global High School Investment Competition 2026–27
**Status:** Draft v3 · **Source for the trigger rules:** `optimized-triggers.md` and `trigger-market-research.md`

**Approved deviation (Nov 29, 2026, signed off by Claire Huang):** the January 2033 transfer is raised by selling down every overweight holding in Section B proportionally (sized to each holding's overweight against target), not from SGOV first. SGOV-first remains an optional setting.

**v3 change note (Nov 29, 2026):** The Phase 6 report and the Phase 5 headline comparison now lead with January 1996–September 2026, not the full 1965–2026 history or the 2015+ real-ETF window. Those two windows remain available as reference or appendix views. Headline 1996–now figures below were computed by running the research backtest engine; they were not typed in. The Trigger 5 Monte Carlo (cautious-case 88.7% vs the 95% target) is unchanged. Trigger 6 follows the research's monthly glide fraction, applied at quarter-ends; January 2033 lands at 26/27 of the way to 10/50/5/35 (see §T6). Phase 2 emits trigger states only; Phase 3 owns weights and conflict resolution.

---

## 1. Purpose

The checker runs on a fixed schedule. It reads market and holdings data and tests six triggers. It produces a short list of recommended trades, each with the reason behind it. The goal is to keep Section B disciplined and explainable: it should grow while the market is healthy, defend in a correction, and move toward a conservative, quality-heavy mix before the 2033–2042 commitments begin. Every recommendation is logged so the team can use it in the competition report.

## 2. Scope

**In scope: Section B only.** This is the \$150,000 portfolio from the 2028 deposit.

| Holding | Target weight | Amount on \$150k |
|---|---|---|
| SPMO (S&P 500 Momentum) | 35% | \$52,500 |
| QUAL (MSCI USA Quality) | 40% | \$60,000 |
| Targeted growth sleeve | 20% | \$30,000 |
| SGOV (0–3 month T-bills) | 5% | \$7,500 |

The growth sleeve is split into two slices:

| Slice | Names (% of Section B) | Total |
|---|---|---|
| AI / IT | MSFT 3, AVGO 2.5, TSM 2.5, ANET 2 | 10% |
| Laura-aligned (art, media, learning) | ADBE 2.5, NWSA 1.5, ADSK 1.5, SHOP 1.5, FIG 1, SCHL 1, DUOL 1 | 10% |

**Out of scope: Section A.** That is the \$300,000 portfolio starting in 2027. The checker only reads Section A's value, for Trigger 5. It never recommends trades inside Section A.

## 3. Baseline behavior

- **Quarterly rebalance.** At each quarter-end, the checker brings Section B back to its current target weights. These are the Section 2 targets, adjusted by any active trigger or by the glide path.
- **No signal, no trade.** If no trigger fires, the only output is the quarterly rebalance.
- **Monthly checks.** Triggers 1, 2 and 4 use month-end data. Trigger 3 runs whenever new quarterly fundamentals come out. Trigger 5 runs every January. Trigger 6 runs every quarter once it has started.

## 4. The six optimized triggers

### Trigger 1: Market correction (defensive, then redeploy)
- **Condition:** the S&P 500 closes a month 10% or more below its 52-week high.
- **Action:** raise SGOV to **35%** of Section B. Fund it pro-rata from SPMO, QUAL and the growth sleeve.
- **Escalation:** at a month-end close 15% or more below the 52-week high, raise SGOV to **50%**.
- **Redeploy:** on the first month-end close above the S&P 500's **10-month moving average**, return SGOV to its target weight. Buy back the equity holdings at their target weights.
- **Reason:** in the January 1996–September 2026 headline backtest this cut Section B's worst drawdown from −46.7% to −30.7% and raised the Sharpe ratio from 0.69 to 0.78, with about the same 12.4% CAGR. The cost is that it lags in quick rebounds. Over the full 1965–2026 history the drawdown cut is the same (−46.7% to −30.7%) and Sharpe rises from 0.55 to 0.62.

### Trigger 2: Momentum underperformance
- **Condition:** SPMO trails the S&P 500 in **three consecutive months**, with a total shortfall of at least **1.5%**.
- **Action:** shift **10 percentage points** from SPMO to QUAL and hold that for **6 months**. Then return to target.
- **Mean-variance check:** the checker also computes a two-asset (SPMO/QUAL) mean-variance tilt from trailing returns and logs it next to the fixed shift. The fixed 10-point shift is the default because it held up better in the backtest. The optimizer's suggestion is capped at that same 10 points.

### Trigger 3: Fundamental deterioration
- **Condition (per stock, growth sleeve):** at least **2 of 3** tests fail, comparing the latest figures with a year earlier:
  - EPS falls by more than 10%
  - ROE falls by more than 3 points
  - Debt/EBITDA rises by more than 0.5×
- **Gate:** before acting, a person must confirm the failure isn't caused by a one-time item, such as a write-down or an acquisition.
- **Action:** halve that name's weight and move the proceeds into QUAL.
- **Current snapshot:** NWSA and SHOP fail 2 of 3 tests, and ADSK and FIG fail 1 of 3. The causes haven't been reviewed yet.

### Trigger 4: Tech valuation expansion unsupported by earnings
- **Condition:** tech's price-to-book relative to the market has a z-score **above 2**, and that relative multiple has risen **more than 25% in 12 months**.
- **Action:** trim the growth sleeve from 20% to **10%**, cutting both slices pro-rata, and move the proceeds into QUAL.
- **Restore:** when the z-score falls **below 0.5**.
- **Status:** not firing (z = 1.13 as of September 2026). A stock-level P/E version is a watch list only.

### Trigger 5: Section A funding shortfall (internal transfer, 2033 only)
- **Watch (each January, 2029–2032):** flag if Section A is below **95% of its 7% growth path**, and a 5% forward projection falls short of the **\$458,112** reserve. Make no early earmark.
- **Action (January 2033 only):** transfer **min(shortfall, Section B value)** from B to A, raised by selling down every overweight holding in Section B proportionally. **Approved deviation (Nov 29, 2026, signed off by Claire Huang):** the January 2033 transfer is raised by selling down every overweight holding in Section B proportionally (sized to each holding's overweight against target), not from SGOV first. SGOV-first remains an optional setting.
- The two sections keep separate books. This is a transfer, not a merge.

### Trigger 6: Glide path to a conservative mix
- **Start:** Q4 2030 (the first move).
- **Path:** move from the current targets to **SPMO 10 / QUAL 50 / growth 5 / SGOV 35** by the research's monthly fraction, a = clip((m−33)/27, 0, 1) with m = 0 at January 2028. It is evaluated at each quarter-end close and traded only quarterly. The first move is Q4 2030 (a = 2/27). The January 2033 trade uses December 2032 data, so it lands at a = 26/27 (about SPMO 10.9 / QUAL 49.6 / growth 5.6 / SGOV 33.9). The exact end mix arrives the following quarter. This matches the research backtest and its published figures. A 10-equal-quarterly-steps mode remains available as a setting.

## 5. Priority when several triggers fire

1. **Trigger 5:** funding (it overrides everything in January 2033)
2. **Trigger 6:** glide path (sets the base targets)
3. **Trigger 1:** correction (sets the SGOV level)
4. **Trigger 4:** tech valuation
5. **Trigger 2:** momentum
6. **Trigger 3:** single-stock fundamentals

**Conflict rules:**
- **SGOV level:** if the glide path and Trigger 1 both set SGOV, use the higher of the two.
- **Order of adjustments:** Triggers 4, 2 and 3 adjust the equity weights that remain after Triggers 6 and 1 are applied.
- **Overlapping cuts:** if Triggers 3 and 4 both cut the same name, apply the larger cut once. Don't stack them.

## 6. Input data

| Data | Frequency | Used by |
|---|---|---|
| Section B holdings and cash, Section A total value | Daily snapshot, month-end official | All, T5 |
| Prices: SPMO, QUAL, SGOV, 11 sleeve names | Daily close | Baseline, T1, T2 |
| S&P 500 index level (52-week high, 10-month MA) | Daily close | T1, T2 |
| Total returns: SPMO vs S&P 500 | Monthly | T2 |
| Fundamentals per name: EPS, ROE, Debt/EBITDA | Quarterly (from filings) | T3 |
| Tech sector vs market price-to-book | Monthly | T4 |
| Calendar (quarter-ends, January checks, Q4 2030 start) | Fixed | T5, T6, baseline |

**Data quality:** if any input is missing or stale, the checker skips that trigger and logs the reason. It never guesses.

## 7. Output format

Each run produces one report and adds a row to the log.

```
Run: 2031-01-02  |  Section B value: $___  |  Triggers fired: T6, T2
Trade                    From -> To weight   Amount    Reason
Sell SPMO                30% -> 20%          $___      T2: SPMO trailed S&P 3 months, -1.8% total
Buy QUAL                 45% -> 55%          $___      T2 shift (6 months, ends 2031-07)
Glide step               ...                 ...       T6: glide 7.4% (2/27) toward 10/50/5/35
Not fired: T1 (S&P -4% from high), T3 (no 2-of-3 fails), T4 (z = 1.2), T5 (watch: A at 98% of path)
```

**Log fields:** date, data timestamp, each trigger's input values and pass/fail, trades recommended, the reason text, and whether a person approved them. The log is append-only and exports to CSV for the report.

## 8. Guardrails

- **No withdrawals before 2033.** Section B money never leaves the portfolio before January 2033.
- **Sections stay separate.** No trades in Section A. Trigger 5 is the only link, and it is a one-time transfer in January 2033.
- **Quarterly rebalance is the baseline.** Triggers only adjust its targets.
- **The checker recommends; a person approves.** It never places trades itself.
- **Weight limits:** weights stay within 0–100%. No single sleeve name goes above 3% of Section B. No leverage, no shorting.
- **Trigger 3 needs a human check** before it acts.

## 9. Non-goals

- Managing or trading Section A.
- Placing live trades or connecting to a brokerage.
- Intraday or daily trading signals. Triggers use month-end data, and fast crashes like 1987 or April 2025 can be missed.
- Picking new stocks or changing the sleeve list. That is a team decision.
- Tax-lot optimization or tax-loss harvesting.
- Forecasting returns beyond the stated rules and the Trigger 5 projection.

## 10. Known limits (from the research)

- **Bull-market lag:** Trigger 1 gives up part of quick rebounds (2009, 2020). Since 2015 the optimized set trailed by about 1.5 points a year.
- **Trigger 5 coverage:** in simulations, Section B can fund the reserve in 94–95% of paths, but only 89–91% if stock returns come in 3 points a year lower. This is a Section A design question.
- **Untested triggers:** free data doesn't go back far enough to backtest Trigger 3, and Trigger 4 uses price-to-book instead of P/E.
- **Past results:** history doesn't guarantee future results.

## 11. Implementation roadmap

The effort figures are rough estimates in focused working days for one or two students. They aren't commitments. The research backtest code in `backtest/` can be reused for Phases 1 and 5.

```mermaid
flowchart LR
  P1[Phase 1: Data pipeline] --> P2[Phase 2: Trigger engine]
  P2 --> P3[Phase 3: Optimization module]
  P2 --> P4[Phase 4: Recommendations and log]
  P3 --> P4
  P4 --> P5[Phase 5: Backtesting]
  P5 --> P6[Phase 6: Report integration]
  P4 --> P6
```

### Phase 1: Data pipeline
- **Goal:** reliable, timestamped inputs for every trigger.
- **Deliverables:**
  - **Price loader:** daily closes for SPMO, QUAL, SGOV, the 11 sleeve names, and the S&P 500 index (^GSPC and SPY).
  - **Derived series:** month-end series, the 52-week high, and the 10-month moving average.
  - **Fundamentals loader:** quarterly EPS, ROE and Debt/EBITDA per sleeve name.
  - **Tech valuation series:** tech-vs-market relative price-to-book, plus its z-score history.
  - **Holdings input:** Section B holdings and Section A total value (CSV or a simple form).
  - **Data checks:** missing or stale data is flagged and never filled with guesses.
- **Depends on:** nothing.
- **Rough effort:** 3–4 days.

### Phase 2: Trigger detection engine
- **Goal:** each of the six triggers as a pure, testable rule (inputs in, fired or not fired out, with values).
- **Deliverables:**
  - **Rule functions:** T1–T6, using the exact Section 4 thresholds.
  - **Config file:** thresholds live in one file, such as `-10%` and `-15%`, the 10-month MA, 3 months / 1.5%, 2-of-3, z > 2 and +25%, z < 0.5, 95% of path, \$458,112, and the Q4 2030 start. Nothing is hard-coded.
  - **State tracking:** T1 defensive/redeploy, T2 six-month hold, T4 trim/restore.
  - **States only:** this phase emits whether each trigger fired, its input values, and its state (for example T1 defensive/redeploy, T2 six-month hold, T4 trim/restore). It does not set target weights. Weights and conflict resolution belong to Phase 3.
  - **Unit tests:** at least one firing case and one non-firing case per trigger, plus edge cases at the exact thresholds.
- **Depends on:** Phase 1 data formats. Fixtures can be built before the live data exists.
- **Rough effort:** 4–5 days.

### Phase 3: Optimization module
- **Goal:** turn fired triggers into target weights. This phase owns the weights and the Section 5 conflict rules.
- **Deliverables:**
  - **T2 shift:** the fixed 10-point SPMO-to-QUAL shift, plus a two-asset mean-variance tilt from trailing returns. The tilt is logged alongside the shift and capped at 10 points.
  - **T4 trim:** cut the sleeve from 20% to 10%, pro-rata across both slices, with the proceeds going to QUAL. Restore below z = 0.5.
  - **T6 glide path:** research monthly fraction a = clip((m−33)/27, 0, 1), evaluated at quarter-end; Q4 2030 is the first move (2/27); January 2033 lands at 26/27, with the exact end mix the next quarter.
  - **T1 SGOV levels:** 35% or 50%, funded pro-rata. When the glide path also sets SGOV, take the higher level.
  - **T5 transfer:** the reserve projection and min(shortfall, B), funded by proportional sales of every overweight holding (approved deviation, Claire Huang, Nov 29, 2026; SGOV-first available as a setting).
  - **Weight checks:** weights sum to 100%, nothing negative, sleeve names capped at 3%, no leverage.
- **Depends on:** Phase 2.
- **Rough effort:** 3–4 days.

### Phase 4: Recommendations and logging
- **Goal:** turn target weights into a clear trade list and a permanent record.
- **Deliverables:**
  - **Trade list:** from current holdings to target weights, in dollars and shares, using the Section 7 report format.
  - **Plain-English reasons:** a reason line for each trade, naming the trigger and its input values.
  - **"Not fired" summary:** each trigger that didn't fire, with its current values.
  - **Decision log:** append-only, with date, data timestamp, trigger values, trades, and a human-approval field. Exports to CSV.
  - **Approval gate:** nothing is marked executed without a person's sign-off.
- **Depends on:** Phases 2 and 3.
- **Rough effort:** 2–3 days.

### Phase 5: Backtesting and validation
- **Goal:** prove that the built checker reproduces the research results.
- **Deliverables:**
  - **Episode replays:** 2008 GFC, the 2009 momentum crash, 2020 COVID, the 2022 rate shock, and other historical momentum crashes, with trades and drawdowns compared against the research document.
  - **Headline run (January 1996–September 2026):** this is the window the Phase 6 report leads with. Baseline vs original vs optimized. Target: match the research figures within rounding (optimized CAGR 12.4%, Sharpe 0.78, max drawdown −30.7%; baseline 12.4%, 0.69, −46.7%; original 12.0%, 0.67, −46.4%).
  - **Full-history reference (1965–2026 proxy):** keep as a secondary check, not the report lead. Research figures: optimized CAGR 12.5%, Sharpe 0.62, max drawdown −30.7%; baseline 12.4%, 0.55, −46.7%.
  - **Out-of-sample checks:** 2000–2026, and the real-ETF window from November 2015 to September 2026 (appendix, not the report lead).
  - **Rolling windows:** 5-year windows and Trigger 5 Monte Carlo coverage, including the cautious case.
  - **Variance write-up:** an explanation of any gap from the research numbers.
- **Depends on:** Phase 4. It also needs Phase 1's historical proxy series.
- **Rough effort:** 4–5 days.

### Phase 6: Report integration
- **Goal:** report-ready material for the competition submission. The report leads with January 1996–September 2026. The 1965–2026 full history and the 2015+ real-ETF window are optional secondary or appendix views.
- **Deliverables:**
  - **Exports:** the decision log and metrics as CSV and formatted tables, including the computed 1996–now headline figures and the 1965–2026 full-history reference.
  - **Charts:** growth, drawdown and SGOV weight over time, defaulting to January 1996–September 2026.
  - **Trigger write-up:** a one-page summary for the report, with each trigger's rule, its reason, and its backtest evidence.
  - **Limits section:** bull-market lag, month-end blind spots, the Trigger 3 and 4 data limits, and Trigger 5 coverage (the cautious-case 88.7% result and the 95% target are left as is).
  - **Rerun process:** a simple run-book for refreshing the numbers before submission.
- **Depends on:** Phases 4 and 5.
- **Rough effort:** 2–3 days.

### Summary

| Phase | Builds on | Rough effort |
|---|---|---|
| 1. Data pipeline | — | 3–4 days |
| 2. Trigger engine | 1 | 4–5 days |
| 3. Optimization module | 2 | 3–4 days |
| 4. Recommendations and log | 2, 3 | 2–3 days |
| 5. Backtesting | 4 (and 1) | 4–5 days |
| 6. Report integration | 4, 5 | 2–3 days |
| **Total** | | **about 18–24 days** |

**Parallel work:** Phase 2's tests can start on fixtures while Phase 1 is being finished. Phase 6 templates can be drafted during Phase 5.
