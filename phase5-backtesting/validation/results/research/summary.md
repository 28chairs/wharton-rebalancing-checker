# Phase 5 validation — research

Run 2026-11-29T12:11:41 (box local, America/Los_Angeles). Inputs: research_snapshot/data.py build_long().
**Verdict: PASS** — primary 83/83, all 441/441 within rounding.
Research drift vs snapshot manifest: none.


## Counts

| group | acceptance | PASS |
|---|---|---|
| episode_data | secondary | 27 |
| episode_trades | primary | 6 |
| episode_trades | secondary | 10 |
| episodes | primary | 16 |
| episodes | secondary | 15 |
| full_period | primary | 9 |
| full_period | secondary | 63 |
| full_period_is | primary | 9 |
| full_period_is | secondary | 63 |
| headline_1996 | primary | 9 |
| oos_2000_2026 | primary | 9 |
| oos_2000_2026 | secondary | 63 |
| oos_etf_2015 | primary | 9 |
| oos_etf_2015 | secondary | 33 |
| prd_acceptance | primary | 6 |
| rolling_5y | primary | 8 |
| rolling_5y | secondary | 49 |
| t5_mc | primary | 2 |
| t5_mc | secondary | 35 |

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
| full_period.original.CAGR | 0.1220 | 0.1222 | PASS | optimized-triggers.md:79 |
| full_period.original.Sharpe | 0.5400 | 0.5365 | PASS | optimized-triggers.md:79 |
| full_period.original.MaxDD | -0.4640 | -0.4641 | PASS | optimized-triggers.md:79 |
| full_period_is.original.CAGR | 0.1450 | 0.1446 | PASS | optimized-triggers.md:80 |
| full_period_is.original.Sharpe | 0.5300 | 0.5309 | PASS | optimized-triggers.md:80 |
| full_period_is.original.MaxDD | -0.4510 | -0.4507 | PASS | optimized-triggers.md:80 |
| oos_2000_2026.original.CAGR | 0.0950 | 0.0946 | PASS | optimized-triggers.md:81 |
| oos_2000_2026.original.Sharpe | 0.5500 | 0.5491 | PASS | optimized-triggers.md:81 |
| oos_2000_2026.original.MaxDD | -0.4640 | -0.4642 | PASS | optimized-triggers.md:81 |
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
| headline_1996.original.CAGR | 0.1200 | 0.1204 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.original.Sharpe | 0.6700 | 0.6663 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.original.MaxDD | -0.4640 | -0.4641 | PASS | rebalancing-checker-prd.md:211 |
| oos_etf_2015.etf_qqq.baseline.CAGR | 0.1620 | 0.1623 | PASS | optimized-triggers.md:109 |
| oos_etf_2015.etf_qqq.baseline.Sharpe | 0.9300 | 0.9335 | PASS | optimized-triggers.md:109 |
| oos_etf_2015.etf_qqq.baseline.MaxDD | -0.2510 | -0.2513 | PASS | optimized-triggers.md:109 |
| oos_etf_2015.etf_qqq.original.CAGR | 0.1550 | 0.1549 | PASS | optimized-triggers.md:110 |
| oos_etf_2015.etf_qqq.original.Sharpe | 0.8900 | 0.8903 | PASS | optimized-triggers.md:110 |
| oos_etf_2015.etf_qqq.original.MaxDD | -0.2560 | -0.2565 | PASS | optimized-triggers.md:110 |
| oos_etf_2015.etf_qqq.optimized.CAGR | 0.1480 | 0.1476 | PASS | optimized-triggers.md:111 |
| oos_etf_2015.etf_qqq.optimized.Sharpe | 0.9200 | 0.9247 | PASS | optimized-triggers.md:111 |
| oos_etf_2015.etf_qqq.optimized.MaxDD | -0.2120 | -0.2119 | PASS | optimized-triggers.md:111 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P5 | 176,300 | 176,307 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Median | 260,800 | 260,813 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Mean | 266,100 | 266,145 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P95 | 407,600 | 407,570 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P_loss | 0.0040 | 0.0044 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_P5 | -0.0830 | -0.0830 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_IQR | 0.2440 | 0.2436 | PASS | optimized-triggers.md:127 |
| rolling_5y.n_windows | 675 | 675 | PASS | optimized-triggers.md:118 |
| t5_mc.historical.y0.02.transfer_2033.P_funded_with_B | 0.9420 | 0.9424 | PASS | optimized-triggers.md:142 |
| t5_mc.haircut.y0.02.transfer_2033.P_funded_with_B | 0.8870 | 0.8866 | PASS | optimized-triggers.md:146 |
| episodes.egfc.baseline.total_return | -0.4330 | -0.4327 | PASS | trigger-market-research.md:57 |
| episodes.egfc.original.total_return | -0.4410 | -0.4415 | PASS | trigger-market-research.md:57 |
| episodes.egfc.optimized.total_return | -0.2840 | -0.2844 | PASS | trigger-market-research.md:57 |
| episodes.e2009mom.baseline.total_return | 0.4610 | 0.4613 | PASS | trigger-market-research.md:64 |
| episodes.e2009mom.original.total_return | 0.5090 | 0.5094 | PASS | trigger-market-research.md:64 |
| episodes.e2009mom.optimized.total_return | 0.3380 | 0.3384 | PASS | trigger-market-research.md:64 |
| episodes.ecovid.baseline.total_return | 0.2440 | 0.2440 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.original.total_return | 0.2100 | 0.2097 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.optimized.total_return | 0.1840 | 0.1837 | PASS | trigger-market-research.md:77 |
| episodes.e2022.baseline.total_return | -0.1860 | -0.1856 | PASS | trigger-market-research.md:88 |
| episodes.e2022.optimized.total_return | -0.1930 | -0.1933 | PASS | trigger-market-research.md:88 |
| episodes.ecovid.baseline.worst_dd | -0.1570 | -0.1570 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.original.worst_dd | -0.1710 | -0.1709 | PASS | trigger-market-research.md:77 |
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

None.

Max |reproduced − research CSV| over 380 numeric targets: 0.446.
