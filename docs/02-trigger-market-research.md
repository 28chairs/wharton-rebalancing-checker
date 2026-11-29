# Market Research Behind the Optimized Section B Triggers

Companion to `03-optimized-triggers.md`, for Claire's Wharton Global High School Investment Competition report (client: Laura Gao). Prepared Nov 29, 2026.
Every number here comes from my own calculations on the data listed in §0, or from a cited source. Scripts: `/workspace/wharton/backtest/research.py`, `daily_ep.py`, `results1.py`. Raw output: `backtest/research_episodes.csv` and `backtest/results_episodes.csv`.

## 0. Data and sources

| Source | What was used | Coverage |
|---|---|---|
| Kenneth R. French Data Library (Dartmouth), CRSP 202609 build: `mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html` | Fama–French factors (market, T-bill); momentum factor (UMD, "Mom"); 6 portfolios sorted on size × prior 12-2 month return (large-cap high-momentum = SPMO proxy); 6 portfolios sorted on size × operating profitability (large-cap high-profitability = QUAL proxy); 12 industry portfolios (BusEq = tech proxy), including annual book-to-market for each industry | Monthly, Jul 1926 (factors) / Jul 1963 (profitability) to Sep 2026 |
| Yahoo Finance via `yfinance` 1.8.0 (adjusted closes) | ^GSPC, SPY, SPMO, MTUM, QUAL, QQQ, XLK, BIL, SGOV, ^IRX (13-week T-bill discount yield), the 11 growth-sleeve stocks, Section A holdings, and annual company financials | Daily, through Nov 27, 2026 |
| Daniel, K. & Moskowitz, T. (2016), "Momentum Crashes," *Journal of Financial Economics* 122(2) | The idea that momentum crashes happen in sharp rebounds after bear markets, and the "bear-market state" filter tested for T2 | — |
| Faber, M. (2007), "A Quantitative Approach to Tactical Asset Allocation," *Journal of Wealth Management* | The 10-month moving-average timing rule used for T1 re-entry | — |

**Conventions.**
- **S&P moves** are daily ^GSPC price changes from peak close to trough close.
- **Sleeve proxy moves** (columns marked "monthly") compound monthly total returns from the month after the S&P peak through the trough month. They miss intra-month moves. For the ETF era, daily ETF moves over the same peak-to-trough dates are shown too.
- **UMD** is the long–short momentum factor (winners minus losers). A long-only momentum fund like SPMO feels a UMD crash as *lagging* the market, not as a loss of that size.
- **Section B results** use the backtest engine in `optimized-triggers.md` §2. "Opt" means the optimized T1+T2+T4 set.

---

## 1. Episodes

### 1.1 1973–74 bear market (oil shock and inflation)
- **Dates:** S&P peak Jan 11, 1973 → trough Oct 3, 1974 (21 months). S&P price **−48.2%**.
- **Sleeves (monthly):** market TR −35.8%, momentum proxy −27.8%, quality proxy −37.9%, tech (BusEq) −45.0%. The UMD factor *gained* +42.1%.
- **T-bills:** the 3-month yield rose from 5.23% to 7.06%, so cash was a real alternative.
- **Triggers:** the first month-end with DD ≥ 10% was Apr 1973. Optimized T1 went defensive in Apr 1973 and re-entered in Jan 1975.
- **Section B (Jan 1973–Sep 1974):** baseline −43.3%, original set −45.1%, **optimized −25.6%**.
- **Lesson:** in slow, grinding bear markets, the 10% tier fires early and a 35–50% SGOV level cuts the loss by nearly half. Deploying SGOV into the decline (Claire's original reading) made it worse.

### 1.2 1987 crash
- **Dates:** S&P peak Aug 25, 1987 → trough Dec 4, 1987. S&P price **−33.5%**, mostly in one day (Oct 19).
- **Sleeves (monthly):** market −24.8%, momentum −25.0%, quality −24.9%, tech −27.3%. UMD −2.7%.
- **T-bills:** 6.18% → 5.43%.
- **Triggers:** T1 fired at the end of October, after the crash, and re-entered in Jun 1988.
- **Section B (Sep–Dec 1987):** baseline −24.1%, optimized −23.6%.
- **Lesson:** month-end triggers can't dodge a one-day crash. T1 protects against *extended* declines, not sudden shocks. This is an argument against making the threshold much smaller than 10%: at 7.5%, turnover rose to 1.1 per year with no better Sharpe in sample.

### 1.3 Dot-com bust (2000–02), the main test for Trigger 4
- **Dates:** S&P peak Mar 24, 2000 → trough Oct 9, 2002 (31 months). S&P price **−49.1%**.
- **Daily ETF moves:** QQQ **−82.9%**, XLK **−81.9%**, SPY −47.5%.
- **Sleeves (monthly):** market −39.3%, momentum −35.8%, quality −30.2%, growth proxy (QQQ) −77.6%. UMD +30.5% overall, but momentum's worst stretch came at the turn: UMD fell −27.8% from Feb 2000 to Jan 2001 (Jan 2001 alone was −25.4%).
- **Valuation signal:** tech's price-to-book relative to the market reached a z-score of **3.07 in Feb 2000**. It first crossed 2 in Jan 1999 (2.37) and stayed above 2 in most months until Sep 2000.
- **T-bills:** 5.72% → 1.53%.
- **Triggers:** optimized T4 trimmed the growth sleeve from 20% to 10% from Jan 1999 to Mar 2001. T1 went defensive in Nov 2000.
- **Section B (Apr 2000–Sep 2002):** baseline −46.7%, original −46.4%, **optimized −30.7%** (T1 alone: −36.0%).
- **Lesson:** valuation-based tech trims matter rarely but a lot. Requiring both a high z-score and a big 12-month jump in the multiple (>25%) kept T4 from firing during the 2010s tech run. Exiting at z < 0.5 instead of z < 1 avoided buying tech back too early in 2001.

### 1.4 Global Financial Crisis (2007–09)
- **Dates:** S&P peak Oct 9, 2007 → trough Mar 9, 2009 (17 months). S&P price **−56.8%**.
- **Daily ETF moves:** SPY −55.2%, QQQ −51.6%, XLK −51.4%, BIL +2.7%.
- **Sleeves (monthly):** market −46.7%, momentum proxy −44.9%, quality proxy −35.4%, tech −44.6%. UMD +15.4%.
- **T-bills:** 3.91% → 0.20%.
- **Triggers:** first month-end DD ≥ 10% was Jan 2008, and T1 went defensive then. It re-entered in Jun 2009, about three months after the bottom.
- **Section B (Nov 2007–Feb 2009):** baseline −43.3%, original −44.1%, **optimized −28.4%**.
- **Lesson:** this is the scenario that threatens the 2033 commitment. A 15% tier taking SGOV to 50% is what turns a −43% hit into −28%. The re-entry lag is the price paid (see 1.5).

### 1.5 2009 momentum crash, plus other momentum crashes in history
- **Mar–May 2009:** UMD **−49.4%**, and Apr 2009 alone was −34.4%, the third-worst month since 1927. Long-only, the momentum proxy rose +11.8% while the market rose +26.1% and the quality proxy +23.1%. UMD's drawdown from Nov 2008 to Sep 2009 was −57.8%.
- **Worst UMD months, 1927–2026:** Aug 1932 −52.6%, Jul 1932 −45.6%, Apr 2009 −34.4%, Sep 1939 −31.4%, Jan 2001 −25.4%, Jun 1938 −24.9%. Worst UMD drawdowns: Jun 1932–Sep 1939 −78.4%, Nov 2008–Sep 2009 −57.8%, Sep 2002–Aug 2004 −31.8%, Feb 2000–Jan 2001 −27.8%.
  - Every top crash came in a **rebound after a bear market**, consistent with Daniel & Moskowitz (2016).
- **Section B, Mar–Dec 2009:** S&P +54.2%; baseline +46.1%; original +50.9%, because its "deploy SGOV" T1 was fully invested into the rebound; **optimized +33.8%**, because it was still defensive until June. Daily: SPY +67.4% and QQQ +78.7% from Mar 9 to Dec 31, 2009.
- **Lesson:**
  - **T2 can't react in time.** A 3-month losing streak confirms the crash after most of it is over. Then momentum tends to recover. Over 1965–2026, after the 48 signal months (3 straight months of momentum trailing the market), momentum *beat* quality over the next 6 months by +2.18 points on average, versus +1.33 points unconditionally. Only 47.9% of signals were followed by momentum lagging quality.
  - That's why T2 is kept small, uses a fixed 6-month hold, and is low priority.
  - The Daniel–Moskowitz bear-state filter was tested and didn't help this portfolio (Sharpe 0.545–0.549 vs 0.550).
  - Also, the T1 re-entry lag is the main cost of the defensive design.

### 1.6 COVID crash (2020)
- **Dates:** S&P peak Feb 19, 2020 → trough Mar 23, 2020 (23 trading days). S&P price **−33.9%**.
- **Daily ETF moves:** SPMO −30.9%, MTUM −34.1%, QUAL −34.1%, QQQ −27.9%, XLK −31.2%, BIL +0.3%.
- **Rebound (Mar 23–Aug 31, 2020):** SPY +57.4%, SPMO +64.9%, MTUM +71.1%, QUAL +56.7%, QQQ +73.3%.
- **T-bills:** 1.54% → −0.04%.
- **Triggers:** month-end DD was ≥ 10% by the end of February, so T1 went defensive then and re-entered at the end of May.
- **Section B (Feb–Dec 2020):** baseline +24.4%, original +21.0%, **optimized +18.4%**. Worst drawdown in the window: −15.7%, −17.1%, and −13.3%.
- **Momentum rotation afterward (Nov 2020–Mar 2021, the vaccine rally):** SPMO +11.4% vs SPY +22.3% and QUAL +21.5%. UMD −23.0%.
- **Lesson:** in a V-shaped crash, defending costs return. That's the main argument against SGOV levels above 50%, and against waiting longer than one month-end close above the 10-month average to re-enter.

### 1.7 2022 rate shock
- **Dates:** S&P peak Jan 3, 2022 → trough Oct 12, 2022. S&P price **−25.4%**.
- **Daily ETF moves:** SPMO −18.6%, MTUM −25.4%, QUAL −27.3%, QQQ −34.3%, XLK −33.1%, SGOV +0.7%.
- **T-bills:** **0.05% → 3.53%**, the fastest rise in this sample. Cash went from earning nothing to a real return.
- **Full-year 2022 (monthly):** momentum proxy (SPMO) −10.5%, S&P TR −18.2%, quality −20.5%. UMD +20.2%.
- **Recovery (Oct 12, 2022–Dec 29, 2023):** SPY +36.0%, SPMO +29.4%, MTUM +19.4%, QUAL +43.6%, QQQ +57.4%.
- **Triggers:** T1 was defensive from Apr to Nov 2022.
- **Section B (2022):** baseline −18.6% (worst −25.1%), **optimized −19.3% (worst −21.2%)**.
- **Lesson:**
  - In a slow, choppy bear market, T1 limits the deepest point but doesn't improve the full-year result.
  - Momentum *helped* in 2022 (energy and value leaders), so a rule that automatically sells SPMO would have hurt.
  - **QUAL is not a safe asset.** It fell more than the S&P. The defensive move should go to SGOV, not to "more quality."

### 1.8 Other episodes checked
- **2018 Q4 selloff:** S&P −19.8% (Sep 20–Dec 24, 2018). SPMO −22.4%, QUAL −20.3%, QQQ −22.0%. T-bills 2.12% → 2.33%. T1 went defensive in Dec 2018 and re-entered in Feb 2019, a whipsaw. Section B Oct 2018–Jun 2019: baseline +1.8%, optimized −1.7%. **This is the typical cost of a false alarm.**
- **2025 tariff shock:** S&P −18.9% (Feb 19–Apr 8, 2025). SPMO −19.7%, QUAL −18.0%, QQQ −22.8%, XLK −25.7%. T-bills 4.22% → 4.18%. No month-end close was 10% below the 252-day high, so **no trigger fired**. Section B Feb–Sep 2025 was +13.6% under every policy.
- **2016 momentum slump:** SPMO +7.2% vs S&P +12.0% and QUAL +8.7%. UMD −18.2%. Shows that SPMO can lag for a year without a crash.

### 1.9 Summary statistics across history (1965-07..2026-09, monthly)
- **Momentum proxy:** CAGR 14.2%, vol 17.1%.
- **Quality proxy:** CAGR 11.5%, vol 15.2%.
- **Tech/growth proxy:** CAGR 11.7%, vol 22.1%.
- **Market:** CAGR 10.7%, vol 15.3%.
- **Correlation of momentum and quality: 0.897.** Shifting weight between them changes risk very little, which is a key reason T2 has little effect.
- **What happened after drawdowns.** The table shows the S&P's next-12-month total return, grouped by its month-end drawdown from the 252-day high (1963–2025):

| Month-end drawdown | Months | Average next-12-month return | Share negative |
|---|---|---|---|
| < 10% | 593 | 11.3% | 19% |
| 10–15% | 67 | 12.8% | 24% |
| 15–20% | 47 | 9.6% | **40%** |
| ≥ 20% | 52 | **20.9%** | 13% |

The 15–20% band was the most dangerous next year, so defending is justified there. After declines of 20% or more, the average next-year return was high. That's why the rule re-enters on a trend signal (the 10-month average) rather than staying defensive until a fixed recovery level.

---

## 2. Reasoning for each adjusted trigger (original vs optimized)

### Trigger 1: Market correction
- **Original (v4):** at S&P DD of 10–15%, deploy Section B's SGOV into equities on a sliding scale ($f = (DD-0.10)/0.05$), with a valuation check.
- **Optimized:** at DD ≥ 10%, raise SGOV to 35%; at DD ≥ 15%, raise it to 50%. Re-enter, deploying SGOV back into equities, on the first month-end close above the S&P's 10-month average.
- **Why:**
  1. SGOV is only 5% of Section B, so deploying it can't move results. Sharpe was 0.545 vs 0.550 for the baseline, and max drawdown was worse (−48.3% vs −46.7%).
  2. In 1973–74, 2000–02, and 2008, declines that reached 10% kept going, to −48%, −49%, and −57%. Buying early made things worse.
  3. The defensive version improved Sharpe at every threshold from 7.5% to 20% and every SGOV level from 25% to 65%, in sample and out of sample.
  4. 15–20% drawdowns had the worst next-year odds (40% negative).
  5. Claire's "deploy SGOV" idea still happens, at the confirmed turn instead of on the way down. The 1987 and 2020 cases show the limits: one-day and V-shaped crashes can't be avoided.

### Trigger 2: Momentum reversal
- **Original:** 3 months of SPMO trailing the S&P → shift about 17.5 points from SPMO to QUAL (the closed-form mean-variance answer), and undo it when momentum outperforms.
- **Optimized:** 3 months plus a cumulative shortfall of at least 1.5% → shift 10 points for a fixed 6 months.
- **Why:**
  - Momentum crashes (2009, 1932, 2001) happen within 1–3 months, so the signal comes too late.
  - After a signal, momentum usually recovered (+2.18 points vs quality over the next 6 months).
  - Momentum and quality move together (correlation 0.90), so shifting between them doesn't cut much risk.
  - Bigger shifts lowered Sharpe (35 points: OOS 0.531).
  - The small, time-limited version is neutral (0.551 vs 0.550) and gives the checker a disciplined, documented response without hurting returns.

### Trigger 3: Fundamental deterioration
- **Original:** count EPS, ROE, and leverage failures; Act at 2 of 3.
- **Optimized:** same thresholds, applied **per stock** (growth sleeve and QUAL's top holdings), plus a check that the drop isn't a one-time accounting item. Halve the name; exit only if all 3 fail. No action on the QUAL ETF itself, since its index methodology re-screens holdings at each scheduled rebalance.
- **Why:** free data covers only about 4 years of company fundamentals, so this can't be backtested. The current snapshot shows why the confirmation step matters. NWSA (EPS −50.2%, ROE −6.7 points) and SHOP (EPS −39.5%, ROE −8.3 points) both fail 2 of 3, and GAAP EPS drops like these can come from one-time items. The causes were not checked.

### Trigger 4: Tech valuation excess
- **Original:** multiple up more than 25% and driving more than half the gain, *or* P/E z-score > 2 → trim up to 50%.
- **Optimized (sector level, testable):** tech's relative price-to-book z-score > 2 **and** a 12-month relative multiple jump > 25% → trim half the growth sleeve into QUAL. Restore at z < 0.5. Stock-level P/E rules stay as a watch list.
- **Why:**
  - Requiring both conditions, plus the lower re-entry level, reduced firings from 8 to 6 in 61 years.
  - Out-of-sample Sharpe rose from 0.574 (original) to 0.588, against a baseline of 0.563. Max drawdown improved to −43.3%.
  - The dot-com case (z = 3.07; QQQ −82.9%) is exactly what this trigger is for.
  - It stayed quiet through the 2010s–2020s tech bull market. The current z is 1.13, so it is not firing.

### Trigger 5: Funding support for Section A
- **Original:** at FR < 0.95 with a projected shortfall, earmark the present value of the shortfall in SGOV inside Section B.
- **Optimized:** monitor every January; make a single transfer of min(shortfall, B) in January 2033, raised by proportional sales of every overweight Section B holding (approved deviation from SGOV-first, signed off by Claire Huang, Nov 29, 2026). The books stay separate.
- **Why:** in a 10,000-path block bootstrap (2007–2026 returns), the early earmark reduced P(funded) from 94.2% to 93.5%, and from 88.7% to 87.7% with a −3%/yr equity haircut. It also lowered the median facility contribution (from \$418.5k to \$411.1k in the historical case). The glide path already builds Section B's SGOV to 35% by 2033. In the GFC stress path, Section A ends about \$66k short, and Section B's \$200k covers it.

### Trigger 6: Horizon glide
- **Original:** linear glide from 2031 to 2033 toward 15/55/10/20.
- **Optimized:** start in Q4 2030 and glide to 10/50/5/35.
- **Why:**
  - Across 675 five-year windows, the 2030.75 start with the cash-heavier end mix narrowed the 2031→2033 interquartile range of returns to 0.244, from 0.268 (v4 example glide) and 0.297 (no glide). Median ending value barely changed (\$260.8k vs \$261.2k).
  - Starting in 2030.0 narrows it a bit more (0.228) but costs more median and raises P(loss) to 0.7%.
  - The 2022 lesson (QUAL fell 27%) is why the end mix gets its safety from SGOV, not just from more quality.
  - This also supports the 2031 co-sponsor range: a narrower spread of outcomes makes the announced range more likely to hold.

---

## 3. Limitations of this research
- Pre-ETF results use academic proxies (correlations: 0.92 with SPMO, 0.97 with QUAL, 0.98 for BusEq with QQQ). The 11-name growth basket only has its own data from 2015, partly.
- Monthly sleeve returns blur the timing of fast crashes. Daily figures are given wherever the ETF existed.
- About 8 major bear markets in 61 years is a small sample. The thresholds were chosen from ranges that held up in sample and out of sample, not from single best points, but the future may differ.
- Shiller CAPE data was downloaded but not used. Valuation for T4 is price-to-book, not P/E.
