# Phase 5 validation — checker_research_match

Run 2026-11-29T12:35:02 (box local, America/Los_Angeles). Inputs: research_snapshot/data.py build_long(). Implementation code hash: b8fa74b574c9.
**Verdict: FAIL** — primary 58/64, all 286/321 within rounding.
Research drift vs snapshot manifest: none.

- Note: policies not implemented by this adapter (targets marked N/A, excluded from verdict): original, t1_original, t2_original, t4_original

## Counts

| group | acceptance | FAIL | N/A | PASS |
|---|---|---|---|---|
| episode_data | secondary | 0 | 0 | 27 |
| episode_trades | primary | 0 | 0 | 6 |
| episode_trades | secondary | 0 | 0 | 10 |
| episodes | primary | 0 | 4 | 12 |
| episodes | secondary | 0 | 3 | 12 |
| full_period | primary | 0 | 3 | 6 |
| full_period | secondary | 0 | 29 | 34 |
| full_period_is | primary | 0 | 3 | 6 |
| full_period_is | secondary | 0 | 29 | 34 |
| headline_1996 | primary | 0 | 3 | 6 |
| oos_2000_2026 | primary | 0 | 3 | 6 |
| oos_2000_2026 | secondary | 0 | 29 | 34 |
| oos_etf_2015 | primary | 0 | 3 | 6 |
| oos_etf_2015 | secondary | 0 | 11 | 22 |
| prd_acceptance | primary | 0 | 0 | 6 |
| rolling_5y | primary | 6 | 0 | 2 |
| rolling_5y | secondary | 29 | 0 | 20 |
| t5_mc | primary | 0 | 0 | 2 |
| t5_mc | secondary | 0 | 0 | 35 |

## Primary targets

| id | target | reproduced | status | source |
|---|---|---|---|---|
| full_period.baseline.CAGR | 0.1240 | 0.1241 | PASS | optimized-triggers.md:58 |
| full_period.baseline.Sharpe | 0.5500 | 0.5503 | PASS | optimized-triggers.md:58 |
| full_period.baseline.MaxDD | -0.4670 | -0.4669 | PASS | optimized-triggers.md:58 |
| full_period_is.baseline.CAGR | 0.1460 | 0.1461 | PASS | optimized-triggers.md:59 |
| full_period_is.baseline.Sharpe | 0.5400 | 0.5420 | PASS | optimized-triggers.md:59 |
| full_period_is.baseline.MaxDD | -0.4330 | -0.4330 | PASS | optimized-triggers.md:59 |
| oos_2000_2026.baseline.CAGR | 0.0960 | 0.0964 | PASS | optimized-triggers.md:60 |
| oos_2000_2026.baseline.Sharpe | 0.5600 | 0.5627 | PASS | optimized-triggers.md:60 |
| oos_2000_2026.baseline.MaxDD | -0.4670 | -0.4669 | PASS | optimized-triggers.md:60 |
| full_period.original.CAGR | 0.1220 | — | N/A | optimized-triggers.md:79 |
| full_period.original.Sharpe | 0.5400 | — | N/A | optimized-triggers.md:79 |
| full_period.original.MaxDD | -0.4640 | — | N/A | optimized-triggers.md:79 |
| full_period_is.original.CAGR | 0.1450 | — | N/A | optimized-triggers.md:80 |
| full_period_is.original.Sharpe | 0.5300 | — | N/A | optimized-triggers.md:80 |
| full_period_is.original.MaxDD | -0.4510 | — | N/A | optimized-triggers.md:80 |
| oos_2000_2026.original.CAGR | 0.0950 | — | N/A | optimized-triggers.md:81 |
| oos_2000_2026.original.Sharpe | 0.5500 | — | N/A | optimized-triggers.md:81 |
| oos_2000_2026.original.MaxDD | -0.4640 | — | N/A | optimized-triggers.md:81 |
| full_period.optimized.CAGR | 0.1250 | 0.1254 | PASS | optimized-triggers.md:82 |
| full_period.optimized.Sharpe | 0.6200 | 0.6209 | PASS | optimized-triggers.md:82 |
| full_period.optimized.MaxDD | -0.3070 | -0.3074 | PASS | optimized-triggers.md:82 |
| full_period_is.optimized.CAGR | 0.1450 | 0.1448 | PASS | optimized-triggers.md:83 |
| full_period_is.optimized.Sharpe | 0.5800 | 0.5831 | PASS | optimized-triggers.md:83 |
| full_period_is.optimized.MaxDD | -0.2680 | -0.2684 | PASS | optimized-triggers.md:83 |
| oos_2000_2026.optimized.CAGR | 0.1020 | 0.1016 | PASS | optimized-triggers.md:84 |
| oos_2000_2026.optimized.Sharpe | 0.6800 | 0.6847 | PASS | optimized-triggers.md:84 |
| oos_2000_2026.optimized.MaxDD | -0.3070 | -0.3075 | PASS | optimized-triggers.md:84 |
| prd.optimized.CAGR | 0.1250 | 0.1254 | PASS | rebalancing-checker-prd.md:212 |
| prd.optimized.Sharpe | 0.6200 | 0.6209 | PASS | rebalancing-checker-prd.md:212 |
| prd.optimized.MaxDD | -0.3070 | -0.3074 | PASS | rebalancing-checker-prd.md:212 |
| prd.baseline.CAGR | 0.1240 | 0.1241 | PASS | rebalancing-checker-prd.md:212 |
| prd.baseline.Sharpe | 0.5500 | 0.5503 | PASS | rebalancing-checker-prd.md:212 |
| prd.baseline.MaxDD | -0.4670 | -0.4669 | PASS | rebalancing-checker-prd.md:212 |
| headline_1996.optimized.CAGR | 0.1240 | 0.1240 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.optimized.Sharpe | 0.7800 | 0.7793 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.optimized.MaxDD | -0.3070 | -0.3074 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.baseline.CAGR | 0.1240 | 0.1237 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.baseline.Sharpe | 0.6900 | 0.6867 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.baseline.MaxDD | -0.4670 | -0.4669 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.original.CAGR | 0.1200 | — | N/A | rebalancing-checker-prd.md:211 |
| headline_1996.original.Sharpe | 0.6700 | — | N/A | rebalancing-checker-prd.md:211 |
| headline_1996.original.MaxDD | -0.4640 | — | N/A | rebalancing-checker-prd.md:211 |
| oos_etf_2015.etf_qqq.baseline.CAGR | 0.1620 | 0.1623 | PASS | optimized-triggers.md:109 |
| oos_etf_2015.etf_qqq.baseline.Sharpe | 0.9300 | 0.9335 | PASS | optimized-triggers.md:109 |
| oos_etf_2015.etf_qqq.baseline.MaxDD | -0.2510 | -0.2513 | PASS | optimized-triggers.md:109 |
| oos_etf_2015.etf_qqq.original.CAGR | 0.1550 | — | N/A | optimized-triggers.md:110 |
| oos_etf_2015.etf_qqq.original.Sharpe | 0.8900 | — | N/A | optimized-triggers.md:110 |
| oos_etf_2015.etf_qqq.original.MaxDD | -0.2560 | — | N/A | optimized-triggers.md:110 |
| oos_etf_2015.etf_qqq.optimized.CAGR | 0.1480 | 0.1476 | PASS | optimized-triggers.md:111 |
| oos_etf_2015.etf_qqq.optimized.Sharpe | 0.9200 | 0.9247 | PASS | optimized-triggers.md:111 |
| oos_etf_2015.etf_qqq.optimized.MaxDD | -0.2120 | -0.2119 | PASS | optimized-triggers.md:111 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P5 | 176,300 | 176,241 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Median | 260,800 | 260,991 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Mean | 266,100 | 266,667 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P95 | 407,600 | 408,710 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P_loss | 0.0040 | 0.0044 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_P5 | -0.0830 | -0.0838 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_IQR | 0.2440 | 0.2475 | FAIL | optimized-triggers.md:127 |
| rolling_5y.n_windows | 675 | 675 | PASS | optimized-triggers.md:118 |
| t5_mc.historical.y0.02.transfer_2033.P_funded_with_B | 0.9420 | 0.9424 | PASS | optimized-triggers.md:142 |
| t5_mc.haircut.y0.02.transfer_2033.P_funded_with_B | 0.8870 | 0.8866 | PASS | optimized-triggers.md:146 |
| episodes.egfc.baseline.total_return | -0.4330 | -0.4327 | PASS | trigger-market-research.md:57 |
| episodes.egfc.original.total_return | -0.4410 | — | N/A | trigger-market-research.md:57 |
| episodes.egfc.optimized.total_return | -0.2840 | -0.2844 | PASS | trigger-market-research.md:57 |
| episodes.e2009mom.baseline.total_return | 0.4610 | 0.4613 | PASS | trigger-market-research.md:64 |
| episodes.e2009mom.original.total_return | 0.5090 | — | N/A | trigger-market-research.md:64 |
| episodes.e2009mom.optimized.total_return | 0.3380 | 0.3384 | PASS | trigger-market-research.md:64 |
| episodes.ecovid.baseline.total_return | 0.2440 | 0.2440 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.original.total_return | 0.2100 | — | N/A | trigger-market-research.md:77 |
| episodes.ecovid.optimized.total_return | 0.1840 | 0.1837 | PASS | trigger-market-research.md:77 |
| episodes.e2022.baseline.total_return | -0.1860 | -0.1856 | PASS | trigger-market-research.md:88 |
| episodes.e2022.optimized.total_return | -0.1930 | -0.1933 | PASS | trigger-market-research.md:88 |
| episodes.ecovid.baseline.worst_dd | -0.1570 | -0.1570 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.original.worst_dd | -0.1710 | — | N/A | trigger-market-research.md:77 |
| episodes.ecovid.optimized.worst_dd | -0.1330 | -0.1328 | PASS | trigger-market-research.md:77 |
| episodes.e2022.baseline.worst_dd | -0.2510 | -0.2513 | PASS | trigger-market-research.md:88 |
| episodes.e2022.optimized.worst_dd | -0.2120 | -0.2119 | PASS | trigger-market-research.md:88 |
| episode_trades.egfc.t1_on | 2008-01 | 2008-01 | PASS | trigger-market-research.md:56 |
| episode_trades.egfc.t1_off | 2009-06 | 2009-06 | PASS | trigger-market-research.md:56 |
| episode_trades.ecovid.t1_on | 2020-02 | 2020-02 | PASS | trigger-market-research.md:76 |
| episode_trades.ecovid.t1_off | 2020-05 | 2020-05 | PASS | trigger-market-research.md:76 |
| episode_trades.e2022.t1_on | 2022-04 | 2022-04 | PASS | trigger-market-research.md:87 |
| episode_trades.e2022.t1_off | 2022-11 | 2022-11 | PASS | trigger-market-research.md:87 |

## Secondary targets not passing

| id | target | reproduced | diff | source |
|---|---|---|---|---|
| rolling_5y.baseline.end_15-55-10-20.start_36.P5 | 152,400 | 152,481 | 80.9240 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.Mean | 272,000 | 272,299 | 299 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.P95 | 425,200 | 425,468 | 268 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.seg31_33_P5 | -0.1750 | -0.1797 | -0.0047 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.seg31_33_IQR | 0.2980 | 0.3055 | 0.0075 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_10-50-5-35.start_33.P5 | 153,400 | 153,608 | 208 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.Median | 272,200 | 272,668 | 468 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.Mean | 268,200 | 268,783 | 583 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.P95 | 415,200 | 415,400 | 200 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.seg31_33_P5 | -0.1600 | -0.1630 | -0.0030 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.seg31_33_IQR | 0.2640 | 0.2691 | 0.0051 | optimized-triggers.md:124 |
| rolling_5y.optimized.end_none.start_none.Median | 261,200 | 261,312 | 112 | optimized-triggers.md:125 |
| rolling_5y.optimized.end_none.start_none.P_loss | 0.0040 | 0.0030 | -0.0010 | optimized-triggers.md:125 |
| rolling_5y.optimized.end_15-55-10-20.start_36.P5 | 175,900 | 176,046 | 146 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.Median | 260,700 | 260,862 | 162 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.Mean | 269,600 | 269,939 | 339 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.P95 | 421,400 | 422,695 | 1,295 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.P_loss | 0.0040 | 0.0030 | -0.0010 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_10-50-5-35.start_24.Median | 258,400 | 258,573 | 173 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.Mean | 263,700 | 264,192 | 492 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.P95 | 399,100 | 400,458 | 1,358 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.P_loss | 0.0070 | 0.0059 | -0.0011 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.seg31_33_IQR | 0.2280 | 0.2303 | 0.0023 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_20-60-10-10.start_33.Median | 261,200 | 261,554 | 354 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.Mean | 271,100 | 271,291 | 191 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.P95 | 427,100 | 426,388 | -712 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.P_loss | 0.0040 | 0.0030 | -0.0010 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.seg31_33_P5 | -0.0850 | -0.0857 | -0.0007 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.seg31_33_IQR | 0.2840 | 0.2847 | 0.0007 | optimized-triggers.md:129 |

Max |reproduced − research CSV| over 263 numeric targets: 1.32e+03.
