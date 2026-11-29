# Section B (Yang) Rebalancing Triggers: Backtest and Optimized Set

Prepared for Claire's Wharton Global High School Investment Competition final report (client: Laura Gao). Prepared Nov 29, 2026.
**Scope:** Section B only (\$150,000 deposited at the start of 2028; horizon 2028–2033). Section A (Yin) is a separate portfolio. It is read only by Trigger 5, and any support is a one-way transfer between two separate books. Taxes are ignored, as the case allows.
Companion document with the episode-by-episode market research: `/workspace/wharton/trigger-market-research.md`. Code and raw result CSVs are in `/workspace/wharton/backtest/`. Chart: `/workspace/wharton/trigger-backtest-chart.png`.

> **Bottom line.** Claire's original trigger set, backtested as written, did not beat plain quarterly rebalancing. Sharpe was 0.54 vs 0.55 over 1965–2026, and max drawdown was −46.4% vs −46.7%. The biggest improvement came from flipping Trigger 1: **defend first, then deploy SGOV when the market confirms a recovery.** Next came Trigger 4 (trim stretched tech) and Trigger 6 (an earlier, more cash-heavy glide). The optimized set kept roughly the same return (12.5% vs 12.4% CAGR) with much less risk. Volatility fell from 15.6% to 13.5%, Sharpe rose from 0.55 to 0.62, and the worst drawdown improved from −46.7% to −30.7%. That held out of sample (2000–2026: Sharpe 0.68 vs 0.56; max drawdown −30.7% vs −46.7%). The cost is giving up part of sharp V-shaped rebounds such as 2009 and 2020, plus more trading.

---

## 1. Optimized trigger set

| # | Trigger | Refined condition (checked at each month-end close) | Action and sizing | Priority | Why (evidence below) |
|---|---|---|---|---|---|
| 5 | Funding support for Section A | Each January from 2029 to 2032: $FR_t = A_t / L_t$ with $L_t = 300{,}000 \times 1.07^{t-2027}$. **Watch** if $FR_t < 0.95$ **and** $A_t(1.05)^{2033-t} < R$, where $R$ = \$458,112 (2% yield, conservative). | **No early earmark.** Report the projected gap each year. In **January 2033**, transfer $T = \min(R - A_{2033},\ B_{2033})$ from B to A, raised by selling down every overweight holding in Section B proportionally (approved deviation from the original SGOV-first order, signed off by Claire Huang, Nov 29, 2026). Each book keeps its own accounting. | 1 (hard requirement) | Monte Carlo: earmarking SGOV early *lowered* the chance of funding the reserve (94.2% → 93.5%) and the median facility contribution, because the earmark gives up growth. By January 2033 the glide path already holds 35% of Section B in SGOV, which is available for the transfer. |
| 6 | Horizon glide | Starts **Q4 2030 (t = 2030.75)**, earlier than 2031. | Move linearly each quarter from 35/40/20/5 to **10/50/5/35** (SPMO/QUAL/Growth/SGOV) by January 2033. | 2 (sets the target mix) | Across 675 historical 5-year windows, this cut the spread of 2031→2033 outcomes (interquartile range of the return) from 0.297 to 0.244, at a cost of about \$0.4k in median ending value. A tighter range is easier to announce to co-sponsors in 2031. |
| 1 | Market correction | S&P 500 drawdown from its 252-trading-day high. **Tier 1: DD ≥ 10%. Tier 2: DD ≥ 15%.** | **Defend:** Tier 1 raises SGOV to **35%** of Section B; Tier 2 raises it to **50%**. SPMO, QUAL, and Growth are cut pro rata. **Deploy:** on the first month-end close above the S&P's 10-month moving average, move SGOV back into equities at target weights (5%, or the glide weight). Keep Claire's valuation review as a qualitative check before redeploying. | 3 (overrides the equity/cash split) | Deploying the 5% SGOV *into* a falling market added nothing (Sharpe 0.545 vs 0.550) and slightly deepened drawdowns (−48.3%). The defensive version improved Sharpe in sample (0.58 vs 0.54) and out of sample (0.65 vs 0.56). Results stay in a stable range for thresholds of 10–12.5% and SGOV levels of 35–50%. |
| 4 | Tech valuation excess | **Sector level:** the 10-year z-score of tech's price-to-book relative to the market is **> 2**, **and** that relative multiple is up **> 25%** (log +0.22) over 12 months. **Stock level (watch):** forward P/E far above the name's own history. | Trim **50% of the growth sleeve** (20% → 10% of Section B) into QUAL. Restore when z < 0.5. At stock level, trim at most half of a single name. | 4 | Out of sample, Sharpe rose from 0.563 to 0.588 and max drawdown improved from −46.7% to −43.3%. It changed state only 6 times in 61 years, which is 3 trims (1967, 1983, 1999), so it is rare and targeted. Current reading (Sept 2026): z = 1.13 with the 12-month change at −1.5%, so it does **not** fire. |
| 2 | Momentum reversal | SPMO trails the S&P 500 for **3 consecutive months**, **and** the 3-month cumulative shortfall is **≥ 1.5%**. | Shift **10 points** from SPMO to QUAL (35/40 → 25/50) for a **fixed 6 months**, then retest. Don't wait for a reversal signal to undo it. | 5 | Risk-neutral on its own (Sharpe 0.551 vs 0.550), so it is kept small. The v4 version (17.5-point shift, exit on reversal) lowered Sharpe to 0.541, and bigger shifts were worse. After a 3-month underperformance streak, momentum went on to beat quality over the next 6 months on average (+2.2 points), and only 48% of signals were followed by momentum lagging quality. |
| 3 | Fundamental deterioration | Per name (growth sleeve, plus QUAL's top holdings if analyzed): **Act if at least 2 of 3** hold: EPS down >10% year over year, ROE down >3 points, Debt/EBITDA up >0.5×. **First confirm the drop isn't a one-time accounting item.** | Halve the name; the proceeds go to QUAL. If all 3 fail, exit. QUAL itself needs no action: the MSCI quality index already reapplies its screens at each scheduled rebalance. | 6 (applied at the quarterly rebalance) | Not backtestable from free data (only about 4 years of company fundamentals are available). The current snapshot flags NWSA and SHOP (2 of 3) and ADSK and FIG (1 of 3). See §4. |

**Conflict rules.**
1. SGOV target = max(glide SGOV, Trigger 1 tier SGOV). The two are never added together.
2. Trigger 4 and Trigger 2 both send weight to QUAL. Apply Trigger 4 first, then Trigger 2. The most QUAL can reach is 40 + 10 + 10 = 60% before Trigger 1 scales equities down.
3. Trigger 1 changes only the equity/cash split. Within the remaining equities, Triggers 2 and 4 still decide the mix.
4. Trigger 5 is decided once a year and acts only in January 2033. It never merges the books.
5. All signals use month-end closes, which serves as a one-period confirmation and avoids reacting to intraday moves. Trades happen at the quarterly rebalance, or immediately when a trigger changes state.

---

## 2. Method

- **Data:** monthly returns, Jul 1963–Sep 2026 (the Kenneth French Data Library uses the CRSP 202609 build), plus daily and monthly adjusted prices from Yahoo Finance (`yfinance` 1.8.0, through Nov 27, 2026).
- **Proxies (spliced, so the real ETF is used wherever it exists):**

| Sleeve | Proxy before the ETF existed | Real data from | Overlap check |
|---|---|---|---|
| SPMO (momentum) | French "BIG HiPRIOR": large-cap, top-30% 12-2 month momentum, value-weighted | SPMO, Nov 2015 | Monthly correlation 0.92 with SPMO; 0.95 with MTUM |
| QUAL (quality) | French "BIG HiOP": large-cap, top-30% operating profitability | QUAL, Aug 2013 | Correlation 0.97 |
| Growth sleeve (11 names) | French 12-industry "BusEq" (business equipment/tech, value-weighted) | QQQ, Apr 1999 | BusEq vs QQQ correlation 0.98. The actual 11-name basket vs QQQ: correlation 0.87 (2015–2026) |
| SGOV | French 1-month T-bill (RF) | BIL, Jul 2007; SGOV, Jul 2020 | — |
| S&P 500 benchmark (T2) | French market return | SPY, Mar 1993 | Correlation 0.987 |
| S&P level for drawdown (T1) | ^GSPC daily price index, 1927 onward | — | — |
| Tech valuation (T4) | French 12-industry annual "Sum of BE / Sum of ME" for BusEq vs the whole market, updated monthly with relative price moves | — | Peaked at z = 3.07 in Feb 2000 |

- **Backtest engine:** starts from 35/40/20/5, rebalances quarterly (Mar/Jun/Sep/Dec), and also rebalances when a trigger changes state. Trading cost is assumed at 5 bps of the dollars traded.
- **Metrics:** CAGR, annualized volatility, Sharpe and Sortino (excess over T-bills), max drawdown (monthly), Calmar, turnover per year, and the number of trigger state changes.
- **Overfitting guard:** parameters were swept in the **in-sample** period (1965-07..1999-12) and checked **out of sample** (2000-01..2026-09, which includes the dot-com bust, the GFC, the 2009 momentum crash, COVID, and 2022). Values were chosen from stable ranges, not single best points. A separate check used the **real ETFs and the real 11-name basket** for 2015–2026. Full sweep: `backtest/sweep_results.csv` (134 configurations) and `backtest/sweep_t1def.csv` (40 configurations).

---

## 3. Backtest results

### 3a. Each trigger alone, and combined (Section B proxy; "events" = number of trigger state changes)

| Configuration | Period | CAGR | Vol | Sharpe | Sortino | Max DD | Calmar | Turnover/yr | Events |
|---|---|---|---|---|---|---|---|---|---|
| Baseline (quarterly rebalance only) | FULL | 12.4% | 15.6% | 0.55 | 0.83 | -46.7% | 0.27 | 0.09 | 0 |
| Baseline (quarterly rebalance only) | IS | 14.6% | 16.1% | 0.54 | 0.82 | -43.3% | 0.34 | 0.09 | 0 |
| Baseline (quarterly rebalance only) | OOS | 9.6% | 15.0% | 0.56 | 0.84 | -46.7% | 0.21 | 0.10 | 0 |
| T1 original (deploy SGOV, scaled 10-15%) | FULL | 12.4% | 15.9% | 0.54 | 0.82 | -48.3% | 0.26 | 0.14 | 57 |
| T1 original | IS | 14.7% | 16.3% | 0.54 | 0.82 | -45.1% | 0.33 | 0.14 | 36 |
| T1 original | OOS | 9.6% | 15.4% | 0.55 | 0.82 | -48.3% | 0.20 | 0.14 | 21 |
| **T1 optimized (defensive tiers + SMA re-entry)** | FULL | 12.5% | 13.7% | 0.61 | 0.93 | -36.0% | 0.35 | 0.68 | 58 |
| T1 optimized | IS | 14.5% | 14.4% | 0.58 | 0.89 | -26.8% | 0.54 | 0.67 | 32 |
| T1 optimized | OOS | 9.9% | 12.8% | 0.65 | 1.01 | -36.0% | 0.28 | 0.68 | 26 |
| T2 original (3 mo, shift 17.5 pts, exit on reversal) | FULL | 12.2% | 15.6% | 0.54 | 0.81 | -47.6% | 0.26 | 0.34 | 46 |
| T2 original | IS | 14.5% | 16.0% | 0.54 | 0.81 | -43.3% | 0.34 | 0.34 | 26 |
| T2 original | OOS | 9.4% | 15.0% | 0.55 | 0.81 | -47.6% | 0.20 | 0.34 | 20 |
| **T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold)** | FULL | 12.4% | 15.6% | 0.55 | 0.83 | -46.1% | 0.27 | 0.24 | 50 |
| T2 optimized | IS | 14.6% | 16.0% | 0.54 | 0.82 | -43.3% | 0.34 | 0.23 | 26 |
| T2 optimized | OOS | 9.6% | 15.0% | 0.56 | 0.84 | -46.1% | 0.21 | 0.26 | 24 |
| T4 original (z>2, trim 50%, exit z<1) | FULL | 12.4% | 15.5% | 0.55 | 0.83 | -44.2% | 0.28 | 0.12 | 8 |
| T4 original | IS | 14.5% | 16.0% | 0.54 | 0.81 | -43.3% | 0.33 | 0.12 | 5 |
| T4 original | OOS | 9.7% | 14.9% | 0.57 | 0.86 | -44.2% | 0.22 | 0.13 | 3 |
| **T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5)** | FULL | 12.5% | 15.5% | 0.56 | 0.85 | -43.3% | 0.29 | 0.11 | 6 |
| T4 optimized | IS | 14.6% | 16.0% | 0.54 | 0.82 | -43.3% | 0.34 | 0.12 | 5 |
| T4 optimized | OOS | 10.0% | 14.8% | 0.59 | 0.89 | -43.3% | 0.23 | 0.11 | 1 |
| Combined original (T1+T2+T4) | FULL | 12.2% | 15.8% | 0.54 | 0.81 | -46.4% | 0.26 | 0.42 | 107 |
| Combined original | IS | 14.5% | 16.2% | 0.53 | 0.80 | -45.1% | 0.32 | 0.43 | 66 |
| Combined original | OOS | 9.5% | 15.2% | 0.55 | 0.81 | -46.4% | 0.20 | 0.41 | 41 |
| **Combined optimized (T1+T2+T4)** | **FULL** | **12.5%** | **13.5%** | **0.62** | **0.95** | **-30.7%** | **0.41** | 0.81 | 104 |
| Combined optimized | IS | 14.5% | 14.3% | 0.58 | 0.89 | -26.8% | 0.54 | 0.81 | 57 |
| Combined optimized | OOS | 10.2% | 12.5% | 0.68 | 1.07 | -30.7% | 0.33 | 0.82 | 47 |

FULL = 1965-07..2026-09; IS = 1965-07..1999-12; OOS = 2000-01..2026-09. Triggers 3, 5, and 6 are not in this table: Trigger 3 can't be backtested, Trigger 5 is covered in §3e, and Trigger 6 is a horizon rule covered in §3d.

### 3b. Parameter sweeps (Sharpe: IS / OOS)

- **T1 deploy (Claire's reading):** every threshold from 7.5% to 20%, with deploy fractions of 0.5 and 1.0, landed at IS Sharpe 0.537–0.545 and OOS 0.550–0.561, against a baseline of 0.542 / 0.563. Max drawdown was always slightly worse (−47.2% to −48.3%). **Conclusion: no effect.** 5% of Section B is too small to matter, and buying into a decline that keeps going deepens the loss.
- **T1 defend, SMA re-entry** (thresholds × SGOV level):

| DD threshold | SGOV 25% | 35% | 50% | 65% |
|---|---|---|---|---|
| 7.5% | 0.552 / 0.597 | 0.555 / 0.613 | 0.554 / 0.635 | 0.548 / 0.649 |
| 10% | 0.563 / 0.611 | 0.572 / 0.637 | 0.581 / 0.672 | 0.586 / 0.702 |
| 12.5% | 0.564 / 0.602 | 0.573 / 0.621 | 0.583 / 0.647 | 0.589 / 0.668 |
| 15% | 0.561 / 0.590 | 0.569 / 0.603 | 0.579 / 0.620 | 0.585 / 0.632 |
| 20% | 0.563 / 0.578 | 0.573 / 0.584 | 0.586 / 0.590 | 0.597 / 0.593 |

Every cell beats the baseline (0.542 / 0.563) in both periods, so the result doesn't depend on picking one exact setting. Re-entering on the 10-month moving average beat re-entering on "drawdown back under 5%" in all 6 matched pairs tested (FULL Sharpe). The **chosen tiers (10% → 35%, 15% → 50%)** scored 0.582 / 0.655 with turnover of 0.68 per year. A flat 50% SGOV at 10% scored a little higher (0.581 / 0.672) but traded more (0.78 per year), and the tiers follow Claire's 10–15% band. 65% SGOV was rejected: it scores higher on paper but would leave most of Section B in T-bills during a recovery, which is too much for the growth section.
- **T2:** across 72 settings (2, 3, or 4 months; δ of 0, 1.5%, or 3%; shifts of 5, 10, 17.5, or 35 points; reversal exit or 6-month hold), FULL Sharpe ranged from 0.528 to 0.551. None beat the baseline meaningfully. Bigger shifts with a reversal exit were the worst (k=3, 35 points: OOS 0.531). The Daniel–Moskowitz bear-market filter (cut momentum when the market's 24-month return is negative) also didn't help (FULL 0.545–0.549).
- **T4:** among the 24 settings, every one with a 50% trim and an exit at z < 0.5 reached OOS Sharpe 0.585–0.588 and max drawdown −43.3%, compared with 0.563 and −46.7% for the baseline.

### 3c. Real-ETF check, 2015-11..2026-09 (SPMO, QUAL, BIL/SGOV, SPY; real signals)

| Growth sleeve | Policy | CAGR | Vol | Sharpe | Sortino | Max DD | Calmar | Events |
|---|---|---|---|---|---|---|---|---|
| QQQ proxy | Baseline | 16.2% | 15.1% | 0.93 | 1.55 | -25.1% | 0.65 | 0 |
| QQQ proxy | Combined original | 15.5% | 15.1% | 0.89 | 1.44 | -25.6% | 0.60 | 16 |
| QQQ proxy | Combined optimized | 14.8% | 13.6% | 0.92 | 1.51 | -21.2% | 0.70 | 19 |
| Actual 11-name basket* | Baseline | 18.0% | 15.4% | 1.02 | 1.72 | -26.4% | 0.68 | 0 |
| Actual 11-name basket* | Combined original | 16.9% | 15.4% | 0.95 | 1.57 | -26.6% | 0.63 | 16 |
| Actual 11-name basket* | Combined optimized | 16.4% | 13.8% | 1.02 | 1.69 | -22.3% | 0.74 | 19 |

*The basket uses only the names trading at each date, with weights rescaled to sum to the sleeve (FIG from Aug 2025, DUOL from Aug 2021). It was picked with hindsight, so its return is overstated. Honest reading: **in this strong, quick-recovery bull market, the optimized set gave up about 1.4–1.6 points of CAGR.** Sharpe was about the same, and it had a smaller drawdown and a better Calmar. The original set did worse than both.

### 3d. Trigger 6 glide path: 675 rolling 5-year windows (start dates 1965-07 to 2021-09; \$150,000 start; windows overlap)

| Triggers | Glide end mix | Glide start | P5 | Median | Mean | P95 | P(loss) | 2031→33 return, P5 | 2031→33 IQR |
|---|---|---|---|---|---|---|---|---|---|
| none | none | — | \$152.3k | \$271.7k | \$275.8k | \$439.2k | 4.6% | −20.6% | 0.333 |
| none | 15/55/10/20 (v4 example) | 2031.0 | \$152.4k | \$272.4k | \$272.0k | \$425.2k | 4.0% | −17.5% | 0.298 |
| none | 10/50/5/35 | 2030.75 | \$153.4k | \$272.2k | \$268.2k | \$415.2k | 4.1% | −16.0% | 0.264 |
| T1+T2+T4 opt. | none | — | \$178.8k | \$261.2k | \$273.2k | \$431.0k | 0.4% | −9.4% | 0.297 |
| T1+T2+T4 opt. | 15/55/10/20 | 2031.0 | \$175.9k | \$260.7k | \$269.6k | \$421.4k | 0.4% | −8.8% | 0.268 |
| **T1+T2+T4 opt.** | **10/50/5/35** | **2030.75** | **\$176.3k** | **\$260.8k** | **\$266.1k** | **\$407.6k** | **0.4%** | **−8.3%** | **0.244** |
| T1+T2+T4 opt. | 10/50/5/35 | 2030.0 | \$175.6k | \$258.4k | \$263.7k | \$399.1k | 0.7% | −8.0% | 0.228 |
| T1+T2+T4 opt. | 20/60/10/10 | 2030.75 | \$177.0k | \$261.2k | \$271.1k | \$427.1k | 0.4% | −8.5% | 0.284 |

Reading: **Trigger 1 provides most of the downside protection.** P5 rises by about \$23–27k, and the chance of ending below \$150k drops from 4.6% to 0.4%. The cost is about \$10–11k of median ending value. **The glide path mainly narrows the 2031→2033 range,** which is what Laura needs before she talks to co-sponsors. Starting in 2030.0 narrows it a little more, but it costs more median and doubles P(loss) to 0.7%, so 2030.75 is the compromise. Full grid: `backtest/results_glide.csv`.

### 3e. Trigger 5 Monte Carlo (labeled model, not a backtest)

The simulation draws 10,000 paths by resampling 12-month blocks of real monthly returns from 2007-07 to 2026-09, with Sections A and B drawn from the same months.
- **Section A proxies:** NVDA, V (SPY before Apr 2008), KO, SCHD (VYM before Nov 2011), SCHY (IDV before May 2021), VIG, VO, SGOV (BIL before Jul 2020), rebalanced monthly.
- **Section B:** the spliced proxies, with the 10/50/5/35 glide starting at 2030.75. Triggers 1–4 are not in the simulation.
- **Funded** means A₂₀₃₃ + min(shortfall, B₂₀₃₃) ≥ R. **C** is the facility contribution: max(0, B − transfer) + max(0, A − R), with no buffer F.

| Scenario | Reserve R (yield) | Policy | P(A alone ≥ R) | P(funded with B) | C P10 | C median |
|---|---|---|---|---|---|---|
| Historical bootstrap | \$458,112 (2%) | Transfer in 2033 only | 74.7% | **94.2%** | \$66.5k | \$418.5k |
| Historical bootstrap | \$458,112 (2%) | Early earmark | 74.7% | 93.5% | \$48.0k | \$411.1k |
| Historical bootstrap | \$448,543 (2.5%) | Transfer in 2033 only | 76.1% | 94.8% | \$76.1k | \$428.0k |
| Historical bootstrap | \$439,305 (3%) | Transfer in 2033 only | 77.6% | 95.2% | \$85.3k | \$437.3k |
| Equity returns −3%/yr | \$458,112 (2%) | Transfer in 2033 only | 59.8% | **88.7%** | \$0 | \$286.8k |
| Equity returns −3%/yr | \$458,112 (2%) | Early earmark | 59.8% | 87.7% | \$0 | \$275.5k |
| Equity returns −3%/yr | \$439,305 (3%) | Transfer in 2033 only | 63.9% | 90.5% | \$5.2k | \$305.6k |

**Historical stress path.** Section A started in Jul 2007 and Section B in Jul 2008, both ending Jun 2013, so the GFC hits both in their first years. Section A ended at \$392,120, about \$66k short of the \$458,112 reserve. Section B ended at \$200,460, enough to cover the gap.

**Takeaways for the report.**
1. With Section B's support, the reserve was funded in about 94–95% of resampled paths, but only 89–91% when equity returns are cut by 3 points a year. A target of "≥95% certainty" is **not** fully met under conservative assumptions. That is a Section A design question; Section A is outside these triggers.
2. Holding money aside in SGOV early (an earmark) does not help, so Trigger 5 should stay a monitoring step plus a single transfer in January 2033.
3. The 2008-style stress path is covered by Section B's backup.

---

## 4. Trigger 3 snapshot (latest annual reports via Yahoo Finance; not a backtest)

| Name | Fiscal year end | EPS change | ROE change | Debt/EBITDA change | Tests failed (of 3) |
|---|---|---|---|---|---|
| MSFT | 2026-06 | +31.6% | +0.6 pt | −0.12× | 0 |
| AVGO | 2025-10 | +287.8% | +19.7 pt | −0.95× | 0 |
| TSM | 2025-12 | +44.7% | +4.4 pt | −0.12× | 0 |
| ANET | 2025-12 | +23.3% | −0.2 pt | n/a | 0 |
| ADBE | 2025-11 | +35.1% | +21.9 pt | −0.08× | 0 |
| **NWSA** | 2026-06 | **−50.2%** | **−6.7 pt** | −0.29× | **2 (Act → confirm first)** |
| ADSK | 2026-01 | +2.1% | −5.5 pt | −0.28× | 1 (Watch) |
| **SHOP** | 2025-12 | **−39.5%** | **−8.3 pt** | −0.74× | **2 (Act → confirm first)** |
| FIG | 2025-12 | Loss widened (−\$3.71 vs −\$1.50) | −27.5 pt | −0.01× | 1 (Watch) |
| SCHL | 2026-05 | Back to profit (\$2.34 vs −\$0.07) | +7.8 pt | −1.44× | 0 |
| DUOL | 2025-12 | +350.5% | +20.0 pt | −0.12× | 0 |

GAAP EPS can swing on one-time items such as investment gains or losses, asset sales, or discontinued operations. The causes behind the NWSA and SHOP drops were **not checked here.** That's why the refined rule says to confirm the drop isn't a one-time item before acting.

---

## 5. Caveats

- **Proxies.** Before the ETFs launched, the sleeves are French academic portfolios, not SPMO or QUAL. SPMO picks the top 100 S&P 500 names by risk-adjusted momentum. The growth sleeve is tech-sector or QQQ data, not the 11 names, except in §3c.
- **Monthly checks.** Signals use month-end closes. The 2025 tariff selloff (S&P −18.9% from peak to trough, Feb 19 to Apr 8, 2025) never closed a month 10% below its high, so Trigger 1 didn't fire. Checking daily would trade more and whipsaw more.
- **Trade-off.** The defensive Trigger 1 gives up part of V-shaped rebounds. Section B returned 33.8% vs 46.1% from Mar to Dec 2009, and 18.4% vs 24.4% from Feb to Dec 2020. It also adds turnover (0.81 vs 0.09 per year).
- **History doesn't repeat exactly.** 61 years includes only about 8 major bear markets. The out-of-sample split and the robustness ranges reduce overfitting but can't remove it.
- **Valuation data.** Trigger 4's valuation uses price-to-book, not P/E. Free per-stock P/E history isn't available, so stock-level Trigger 4 is a watch rule only. Shiller CAPE data was downloaded but not used.
- **Not personal investment advice.** These figures are research for a competition.
