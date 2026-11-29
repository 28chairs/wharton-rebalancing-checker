# Phase 5 validation — checker_shipped

Run 2026-11-29T12:15:36 (box local, America/Los_Angeles). Inputs: research_snapshot/data.py build_long(). Implementation code hash: d607d80f500a.
**Verdict: FAIL** — primary 51/64, all 257/321 within rounding.
Research drift vs snapshot manifest: none.

- Note: policies not implemented by this adapter (targets marked N/A, excluded from verdict): original, t1_original, t2_original, t4_original

## Counts

| group | acceptance | FAIL | N/A | PASS |
|---|---|---|---|---|
| episode_data | secondary | 0 | 0 | 27 |
| episode_trades | primary | 0 | 0 | 6 |
| episode_trades | secondary | 0 | 0 | 10 |
| episodes | primary | 5 | 4 | 7 |
| episodes | secondary | 0 | 3 | 12 |
| full_period | primary | 0 | 3 | 6 |
| full_period | secondary | 1 | 29 | 33 |
| full_period_is | primary | 0 | 3 | 6 |
| full_period_is | secondary | 0 | 29 | 34 |
| headline_1996 | primary | 0 | 3 | 6 |
| oos_2000_2026 | primary | 1 | 3 | 5 |
| oos_2000_2026 | secondary | 5 | 29 | 29 |
| oos_etf_2015 | primary | 1 | 3 | 5 |
| oos_etf_2015 | secondary | 1 | 11 | 21 |
| prd_acceptance | primary | 0 | 0 | 6 |
| rolling_5y | primary | 5 | 0 | 3 |
| rolling_5y | secondary | 32 | 0 | 17 |
| t5_mc | primary | 1 | 0 | 1 |
| t5_mc | secondary | 12 | 0 | 23 |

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
| full_period.optimized.CAGR | 0.1250 | 0.1255 | PASS | optimized-triggers.md:82 |
| full_period.optimized.Sharpe | 0.6200 | 0.6213 | PASS | optimized-triggers.md:82 |
| full_period.optimized.MaxDD | -0.3070 | -0.3074 | PASS | optimized-triggers.md:82 |
| full_period_is.optimized.CAGR | 0.1450 | 0.1448 | PASS | optimized-triggers.md:83 |
| full_period_is.optimized.Sharpe | 0.5800 | 0.5833 | PASS | optimized-triggers.md:83 |
| full_period_is.optimized.MaxDD | -0.2680 | -0.2684 | PASS | optimized-triggers.md:83 |
| oos_2000_2026.optimized.CAGR | 0.1020 | 0.1011 | FAIL | optimized-triggers.md:84 |
| oos_2000_2026.optimized.Sharpe | 0.6800 | 0.6817 | PASS | optimized-triggers.md:84 |
| oos_2000_2026.optimized.MaxDD | -0.3070 | -0.3074 | PASS | optimized-triggers.md:84 |
| prd.optimized.CAGR | 0.1250 | 0.1255 | PASS | rebalancing-checker-prd.md:212 |
| prd.optimized.Sharpe | 0.6200 | 0.6213 | PASS | rebalancing-checker-prd.md:212 |
| prd.optimized.MaxDD | -0.3070 | -0.3074 | PASS | rebalancing-checker-prd.md:212 |
| prd.baseline.CAGR | 0.1240 | 0.1241 | PASS | rebalancing-checker-prd.md:212 |
| prd.baseline.Sharpe | 0.5500 | 0.5503 | PASS | rebalancing-checker-prd.md:212 |
| prd.baseline.MaxDD | -0.4670 | -0.4669 | PASS | rebalancing-checker-prd.md:212 |
| headline_1996.optimized.CAGR | 0.1240 | 0.1240 | PASS | rebalancing-checker-prd.md:211 |
| headline_1996.optimized.Sharpe | 0.7800 | 0.7798 | PASS | rebalancing-checker-prd.md:211 |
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
| oos_etf_2015.etf_qqq.optimized.CAGR | 0.1480 | 0.1475 | FAIL | optimized-triggers.md:111 |
| oos_etf_2015.etf_qqq.optimized.Sharpe | 0.9200 | 0.9233 | PASS | optimized-triggers.md:111 |
| oos_etf_2015.etf_qqq.optimized.MaxDD | -0.2120 | -0.2121 | PASS | optimized-triggers.md:111 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P5 | 176,300 | 176,502 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Median | 260,800 | 259,851 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Mean | 266,100 | 265,992 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P95 | 407,600 | 406,843 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P_loss | 0.0040 | 0.0044 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_P5 | -0.0830 | -0.0829 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_IQR | 0.2440 | 0.2408 | FAIL | optimized-triggers.md:127 |
| rolling_5y.n_windows | 675 | 675 | PASS | optimized-triggers.md:118 |
| t5_mc.historical.y0.02.transfer_2033.P_funded_with_B | 0.9420 | 0.9426 | FAIL | optimized-triggers.md:142 |
| t5_mc.haircut.y0.02.transfer_2033.P_funded_with_B | 0.8870 | 0.8867 | PASS | optimized-triggers.md:146 |
| episodes.egfc.baseline.total_return | -0.4330 | -0.4327 | PASS | trigger-market-research.md:57 |
| episodes.egfc.original.total_return | -0.4410 | — | N/A | trigger-market-research.md:57 |
| episodes.egfc.optimized.total_return | -0.2840 | -0.2826 | FAIL | trigger-market-research.md:57 |
| episodes.e2009mom.baseline.total_return | 0.4610 | 0.4613 | PASS | trigger-market-research.md:64 |
| episodes.e2009mom.original.total_return | 0.5090 | — | N/A | trigger-market-research.md:64 |
| episodes.e2009mom.optimized.total_return | 0.3380 | 0.3391 | FAIL | trigger-market-research.md:64 |
| episodes.ecovid.baseline.total_return | 0.2440 | 0.2440 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.original.total_return | 0.2100 | — | N/A | trigger-market-research.md:77 |
| episodes.ecovid.optimized.total_return | 0.1840 | 0.1826 | FAIL | trigger-market-research.md:77 |
| episodes.e2022.baseline.total_return | -0.1860 | -0.1856 | PASS | trigger-market-research.md:88 |
| episodes.e2022.optimized.total_return | -0.1930 | -0.1936 | FAIL | trigger-market-research.md:88 |
| episodes.ecovid.baseline.worst_dd | -0.1570 | -0.1570 | PASS | trigger-market-research.md:77 |
| episodes.ecovid.original.worst_dd | -0.1710 | — | N/A | trigger-market-research.md:77 |
| episodes.ecovid.optimized.worst_dd | -0.1330 | -0.1337 | FAIL | trigger-market-research.md:77 |
| episodes.e2022.baseline.worst_dd | -0.2510 | -0.2513 | PASS | trigger-market-research.md:88 |
| episodes.e2022.optimized.worst_dd | -0.2120 | -0.2121 | PASS | trigger-market-research.md:88 |
| episode_trades.egfc.t1_on | 2008-01 | 2008-01 | PASS | trigger-market-research.md:56 |
| episode_trades.egfc.t1_off | 2009-06 | 2009-06 | PASS | trigger-market-research.md:56 |
| episode_trades.ecovid.t1_on | 2020-02 | 2020-02 | PASS | trigger-market-research.md:76 |
| episode_trades.ecovid.t1_off | 2020-05 | 2020-05 | PASS | trigger-market-research.md:76 |
| episode_trades.e2022.t1_on | 2022-04 | 2022-04 | PASS | trigger-market-research.md:87 |
| episode_trades.e2022.t1_off | 2022-11 | 2022-11 | PASS | trigger-market-research.md:87 |

## Secondary targets not passing

| id | target | reproduced | diff | source |
|---|---|---|---|---|
| oos_2000_2026.t4_optimized.CAGR | 0.1000 | 0.0990 | -0.0010 | optimized-triggers.md:78 |
| oos_2000_2026.t4_optimized.Sharpe | 0.5900 | 0.5846 | -0.0054 | optimized-triggers.md:78 |
| oos_2000_2026.t4_optimized.Sortino | 0.8900 | 0.8828 | -0.0072 | optimized-triggers.md:78 |
| full_period.optimized.turnover | 0.8100 | 0.8201 | 0.0101 | optimized-triggers.md:82 |
| oos_2000_2026.optimized.Sortino | 1.0700 | 1.0612 | -0.0088 | optimized-triggers.md:84 |
| oos_2000_2026.optimized.turnover | 0.8200 | 0.8361 | 0.0161 | optimized-triggers.md:84 |
| oos_etf_2015.etf_basket.optimized.Calmar | 0.7400 | 0.7344 | -0.0056 | optimized-triggers.md:114 |
| rolling_5y.baseline.end_15-55-10-20.start_36.P5 | 152,400 | 152,531 | 131 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.Median | 272,400 | 272,501 | 101 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.Mean | 272,000 | 271,795 | -205 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.P95 | 425,200 | 425,871 | 671 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.seg31_33_P5 | -0.1750 | -0.1742 | 0.0008 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_15-55-10-20.start_36.seg31_33_IQR | 0.2980 | 0.2965 | -0.0015 | optimized-triggers.md:123 |
| rolling_5y.baseline.end_10-50-5-35.start_33.P5 | 153,400 | 153,696 | 296 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.Median | 272,200 | 271,712 | -488 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.Mean | 268,200 | 267,911 | -289 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.P95 | 415,200 | 413,282 | -1,918 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.seg31_33_P5 | -0.1600 | -0.1527 | 0.0073 | optimized-triggers.md:124 |
| rolling_5y.baseline.end_10-50-5-35.start_33.seg31_33_IQR | 0.2640 | 0.2616 | -0.0024 | optimized-triggers.md:124 |
| rolling_5y.optimized.end_none.start_none.Median | 261,200 | 262,190 | 990 | optimized-triggers.md:125 |
| rolling_5y.optimized.end_none.start_none.Mean | 273,200 | 273,334 | 134 | optimized-triggers.md:125 |
| rolling_5y.optimized.end_none.start_none.seg31_33_P5 | -0.0940 | -0.0932 | 0.0008 | optimized-triggers.md:125 |
| rolling_5y.optimized.end_none.start_none.seg31_33_IQR | 0.2970 | 0.2962 | -0.0008 | optimized-triggers.md:125 |
| rolling_5y.optimized.end_15-55-10-20.start_36.P5 | 175,900 | 176,339 | 439 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.Median | 260,700 | 260,995 | 295 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.P95 | 421,400 | 419,716 | -1,684 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.seg31_33_P5 | -0.0880 | -0.0854 | 0.0026 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.seg31_33_IQR | 0.2680 | 0.2699 | 0.0019 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_10-50-5-35.start_24.P5 | 175,600 | 175,918 | 318 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.Median | 258,400 | 257,553 | -847 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.Mean | 263,700 | 263,547 | -153 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.P95 | 399,100 | 398,296 | -804 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.P_loss | 0.0070 | 0.0089 | 0.0019 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.seg31_33_P5 | -0.0800 | -0.0780 | 0.0020 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_20-60-10-10.start_33.P5 | 177,000 | 176,815 | -185 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.Median | 261,200 | 262,102 | 902 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.Mean | 271,100 | 271,207 | 107 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.P95 | 427,100 | 426,048 | -1,052 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.seg31_33_P5 | -0.0850 | -0.0842 | 0.0008 | optimized-triggers.md:129 |
| t5_mc.historical.y0.02.transfer_2033.C_P10 | 66,500 | 66,326 | -174 | optimized-triggers.md:142 |
| t5_mc.historical.y0.02.transfer_2033.C_median | 418,500 | 418,083 | -417 | optimized-triggers.md:142 |
| t5_mc.historical.y0.02.earmark.C_median | 411,100 | 410,752 | -348 | optimized-triggers.md:143 |
| t5_mc.historical.y0.025.transfer_2033.C_P10 | 76,100 | 75,895 | -205 | optimized-triggers.md:144 |
| t5_mc.historical.y0.025.transfer_2033.C_median | 428,000 | 427,652 | -348 | optimized-triggers.md:144 |
| t5_mc.historical.y0.03.transfer_2033.C_P10 | 85,300 | 85,133 | -167 | optimized-triggers.md:145 |
| t5_mc.historical.y0.03.transfer_2033.C_median | 437,300 | 436,889 | -411 | optimized-triggers.md:145 |
| t5_mc.haircut.y0.02.transfer_2033.C_median | 286,800 | 286,396 | -404 | optimized-triggers.md:146 |
| t5_mc.haircut.y0.02.earmark.C_median | 275,500 | 274,934 | -566 | optimized-triggers.md:147 |
| t5_mc.haircut.y0.03.transfer_2033.C_P10 | 5,200 | 5,018 | -182 | optimized-triggers.md:148 |
| t5_mc.haircut.y0.03.transfer_2033.C_median | 305,600 | 305,202 | -398 | optimized-triggers.md:148 |
| t5_mc.stress.B_2013 | 200,460 | 200,322 | -138 | optimized-triggers.md:150 |

Max |reproduced − research CSV| over 263 numeric targets: 1.93e+03.
