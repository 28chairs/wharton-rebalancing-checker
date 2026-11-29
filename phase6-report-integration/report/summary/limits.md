# Limits of the rebalancing checker evidence

Generated 2026-11-29 13:09 PT from: metrics **phase5**, Monte Carlo **phase5**.

## Data
- **Proxies, not the real holdings, before the ETFs existed.** SPMO = French large-cap high-momentum portfolio until Nov 2015; QUAL = French large-cap high-profitability portfolio until Aug 2013; growth sleeve = French BusEq (tech) industry until Apr 1999, then QQQ, not the 11 chosen names; SGOV = 1-month T-bill, then BIL (Jul 2007) and SGOV (Jul 2020).
- **The real 11-name basket was picked with hindsight**, so its 2015–2026 returns are overstated (FIG only from Aug 2025, DUOL from Aug 2021).
- **Replay hindsight:** the Phase 4 replay holds today's 11 growth names back to 1996 (proxied before they list), so its extra return over the 12.4% headline (like-for-like research value 13.2% CAGR (research rules applied to the replay's own prices) vs replay 13.2%) is **not evidence for the strategy**.
- **T3 skipped** in all 151 replay runs: no point-in-time fundamentals history exists.
- **SGOV peaks above 50% in the replay** (52.0% (2002-08), 56.1% (2008-11)) are month-end weights after drift in months without a run, not post-trade weights; post-trade SGOV in the replay log peaks at 50.0% (the 50% tier).
- **Trigger 3 is untested:** only about 4 years of free company fundamentals exist. GAAP EPS swings on one-time items, so the human gate is required. Current flags (NWSA, SHOP) have **not** had their causes reviewed.
- **Trigger 4 uses price-to-book, not P/E** (no free P/E history). The stock-level P/E rule is a watch list only.
- **Signals:** latest readings and the T2 hit rate come from Phase 1 signals (`1927-12`..`2026-10`, complete months only). Phase 1's T2 series starts 2015-11 (real SPMO vs SPY), so the T2 hit rate rests on 8 signal months, a much shorter sample than the 1965+ research proxy. Official T4 values lag ~1–2 months (French data); later months exist only as an XLK/SPY nowcast, which the checker does not act on. The research backtest engine itself still runs on the research signals, which match Phase 1 exactly over 1963-07..2026-09.
- **Month-end blind spot:** signals use month-end closes. Per `trigger-market-research.md`, the 2025 tariff selloff (S&P −18.9% peak to trough, Feb 19–Apr 8, 2025) never closed a month 10% below its high, so T1 did not fire; fast crashes such as 1987 can be caught late or missed.

## Look-ahead and overfitting
- Parameters were swept in-sample (1965-07..1999-12) and checked out-of-sample (2000-01..2026-09), choosing stable ranges rather than single best points. That reduces overfitting but cannot remove it: 61 years contain only about 8 major bear markets.
- Swept configurations: 133 (plus the baseline) in the main sweep + 40 T1-defend settings. Every extra configuration tried raises the chance that the best one looks good by luck.
- T4 fired in only 2 state changes in HEADLINE 1996-01..2026-09 (6 over FULL 1965-07..2026-09), so its evidence rests on a handful of episodes (mainly 1999–2000).
- Checker reproduction of these research numbers: headline_1996.optimized.CAGR: research 0.124 vs checker 0.124 (pass); headline_1996.optimized.Sharpe: research 0.78 vs checker 0.7793 (pass); headline_1996.optimized.MaxDD: research -0.307 vs checker -0.3074 (pass); headline_1996.baseline.CAGR: research 0.124 vs checker 0.1237 (pass); headline_1996.baseline.Sharpe: research 0.69 vs checker 0.6867 (pass); headline_1996.baseline.MaxDD: research -0.467 vs checker -0.4669 (pass); full_period.optimized.CAGR: research 0.125 vs checker 0.1254 (pass); full_period.optimized.Sharpe: research 0.62 vs checker 0.6209 (pass); full_period.optimized.MaxDD: research -0.307 vs checker -0.3074 (pass); oos_2000_2026.optimized.Sharpe: research 0.68 vs checker 0.6847 (pass); oos_2000_2026.optimized.MaxDD: research -0.307 vs checker -0.3075 (pass); oos_etf_2015.etf_qqq.optimized.Sharpe: research 0.92 vs checker 0.9247 (pass); phase4_replay_1996_2026.like_for_like.CAGR: research 0.1321 vs checker 0.1321 (pass); phase4_replay_1996_2026.like_for_like.Sharpe: research 0.8322 vs checker 0.8324 (pass); phase4_replay_1996_2026.like_for_like.MaxDD: research -0.2879 vs checker -0.2878 (pass); phase4_replay_1996_2026.targets_max_abs_diff_151_runs: research 0 vs checker 2.776e-17 (pass).

## Bull-market lag (the cost of defending)
- In the real-ETF window (2015-11..2026-09) the optimized set trailed the baseline by 1.5% CAGR a year with the QQQ proxy sleeve and 1.6% with the actual basket, for a smaller drawdown.
- V-shaped rebounds: 2009 momentum crash period return 33.8% optimized vs 46.1% baseline; COVID 2020 18.4% vs 24.4%.
- Turnover in HEADLINE 1996-01..2026-09 rises from 0.10 to 0.78 per year.

## Costs and taxes
- Trading cost is a flat 5 bps of dollars traded. Bid-ask spreads on the smaller sleeve names, and market impact in stressed months, could be higher.
- Taxes are ignored, as the case allows ("teams do not need to account for personal income taxes, capital gains taxes"). In a real taxable account the extra T1 turnover would realize gains.

## Regime risk
- The report leads with HEADLINE 1996-01..2026-09. The full-history reference is FULL 1965-07..2026-09; the real-ETF window (2015-11..2026-09) is an appendix view. Appendix windows: Research engine, reference window, not checker-validated; the 1996–now lead is the checker-validated part. Evidence is mostly from US large caps. A long, slow bear market with no clean recovery above the 10-month MA could keep SGOV at 35–50% while equities chop, or whipsaw it in and out.
- Momentum's behavior in sharp reversals (2009) is the main T2 risk; T2 is deliberately small.
- Trigger 5 execution: the January 2033 transfer is raised by selling down every overweight Section B holding proportionally, not SGOV first (approved deviation from the PRD, signed off by Claire Huang, Nov 29, 2026; PRD/README commit 4f37f65). The Monte Carlo models the transfer amount, not which holdings are sold to raise it. The replay ends in 2026 and contains no T5 event.
- Trigger 5 coverage: with Section B's support the reserve was funded in 94.2% of resampled paths at a 2% reserve yield, but only 88.7% if equity returns are 3 pts/yr lower. A "≥95% certainty" target is **not** fully met under conservative assumptions; that is a Section A design question. The Monte Carlo resamples 2007–2026 blocks only and excludes Triggers 1–4.

## Appendix windows
- Lead charts (`charts/growth.png`, `drawdown.png`, `sgov_weight.png`) use the default window HEADLINE 1996-01..2026-09.
- **Appendix charts are Research engine, reference window, not checker-validated.** The 1996–now lead is the checker-validated part (Phase 5 time series and validation). The appendix is intentionally research-based: Phase 5 publishes only the 1996–now series.
- Full-history charts (1965-07..2026-09) and real-ETF charts (2015-11..2026-09) are written to `charts/appendix_full_1965-2026/` and `charts/appendix_etf_2015-2026/` unless `--no-appendix` is set.
- To make either window the lead, rerun with `--start 1965-07 --end 2026-09` or `--start 2015-11 --end 2026-09`.

## Competition constraints (case.txt, ips.txt)
- Contributions: $300,000 at the start of 2027 (Section A) and $150,000 at the start of 2028 (Section B); no other additions or withdrawals before 2033.
- Ten fixed $50,000 payments 2033–2042 must be funded **by the portfolio** with a high degree of certainty; no reliance on co-sponsors or grants. The team must define and justify that certainty level.
- Laura begins approaching co-sponsors in 2031 and needs a credible **range** for her 2033 facility contribution, which must not endanger the operating commitment (the reason for T6).
- WInS trading-period gains/losses must not be added to Laura's projections; these backtests are a policy test, not a projection of her actual balance.
- IPS: quarterly rebalancing for both sections; Section B additionally uses event-triggered rebalancing, and Section B covers Section A shortfalls. PRD guardrail: the checker never trades Section A; T5 (one transfer in January 2033) is the only link.
- Past results do not guarantee future results. These figures are competition research, not personal investment advice.
