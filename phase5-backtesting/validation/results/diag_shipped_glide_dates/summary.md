# Phase 5 validation — checker_shipped

Run 2026-11-29T12:42:36 (box local, America/Los_Angeles). Inputs: research_snapshot/data.py build_long(). Implementation code hash: 5f0614b8c06e.
**Verdict: FAIL** — primary 2/8, all 28/57 within rounding.
Research drift vs snapshot manifest: none.

- Note: policies not implemented by this adapter (targets marked N/A, excluded from verdict): original, t1_original, t2_original, t4_original

## Counts

| group | acceptance | FAIL | PASS |
|---|---|---|---|
| rolling_5y | primary | 6 | 2 |
| rolling_5y | secondary | 23 | 26 |

## Primary targets

| id | target | reproduced | status | source |
|---|---|---|---|---|
| rolling_5y.optimized.end_10-50-5-35.start_33.P5 | 176,300 | 176,241 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Median | 260,800 | 260,991 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.Mean | 266,100 | 266,662 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P95 | 407,600 | 408,710 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.P_loss | 0.0040 | 0.0044 | PASS | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_P5 | -0.0830 | -0.0838 | FAIL | optimized-triggers.md:127 |
| rolling_5y.optimized.end_10-50-5-35.start_33.seg31_33_IQR | 0.2440 | 0.2475 | FAIL | optimized-triggers.md:127 |
| rolling_5y.n_windows | 675 | 675 | PASS | optimized-triggers.md:118 |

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
| rolling_5y.optimized.end_15-55-10-20.start_36.P5 | 175,900 | 176,046 | 146 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.Median | 260,700 | 260,851 | 151 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.Mean | 269,600 | 269,933 | 333 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_15-55-10-20.start_36.P95 | 421,400 | 422,695 | 1,295 | optimized-triggers.md:126 |
| rolling_5y.optimized.end_10-50-5-35.start_24.Median | 258,400 | 258,570 | 170 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.Mean | 263,700 | 264,187 | 487 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.P95 | 399,100 | 400,458 | 1,358 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_10-50-5-35.start_24.seg31_33_IQR | 0.2280 | 0.2303 | 0.0023 | optimized-triggers.md:128 |
| rolling_5y.optimized.end_20-60-10-10.start_33.Mean | 271,100 | 271,286 | 186 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.P95 | 427,100 | 427,483 | 383 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.seg31_33_P5 | -0.0850 | -0.0857 | -0.0007 | optimized-triggers.md:129 |
| rolling_5y.optimized.end_20-60-10-10.start_33.seg31_33_IQR | 0.2840 | 0.2847 | 0.0007 | optimized-triggers.md:129 |

Max |reproduced − research CSV| over 56 numeric targets: 1.32e+03.
