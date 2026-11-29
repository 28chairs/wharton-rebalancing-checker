# Replay vs research engine (1996-01..2026-09)

Research = `backtest/engine.py` with `configs.opt()` (combined optimized T1+T2+T4) and the quarterly-rebalance baseline, on `backtest/data.py` sleeve returns. Replay = this checker (Phase 1 -> trigger_engine -> optimize -> recommend), whole shares, $100 minimum, SGOV sweep, per-name growth sleeve (real names where they trade, research GRO proxy before), no costs.

## Max drawdown (monthly)

| | 1996-01..2026-09 | 2000-01..2026-09 |
|---|---|---|
| Replay (checker) | -28.8% (2007-10 -> 2009-02) | -28.8% (2007-10 -> 2009-02) |
| Research optimized | -30.7% | -30.7% |
| Research baseline | -46.7% | -46.7% |
| optimized-triggers.md (OOS 2000-2026) | | -30.7% vs -46.7% |

CAGR: replay 13.2%, research optimized 12.4%, baseline 12.4%.

## Episodes (worst drawdown inside the window)

| Episode | Replay | Research optimized |
|---|---|---|
| Dot-com bust (2000-04..2002-09) | -27.4% | -30.7% |
| GFC (2007-11..2009-02) | -28.8% | -28.4% |
| COVID crash+rebound (2020-02..2020-12) | -13.4% | -13.3% |

## SGOV peaks

| Window | Replay max SGOV weight (after trades) | Research max SGOV target |
|---|---|---|
| 2000-02 | 52.0% (2002-08) | 50.0% (2001-02) |
| 2008-09 | 56.1% (2008-11) | 50.0% (2008-03) |
| 2020 | 50.0% (2020-03) | 50.0% (2020-03) |

## Trigger on/off months

- **T1**: identical.
  - replay: 1998-08 on, 1998-10 off, 2000-11 on, 2002-03 off, 2002-04 on, 2003-04 off, 2008-01 on, 2009-06 off, 2010-05 on, 2010-07 off, 2010-08 on, 2010-09 off, 2011-08 on, 2012-01 off, 2018-12 on, 2019-02 off, 2020-02 on, 2020-05 off, 2022-04 on, 2022-11 off, 2022-12 on, 2023-01 off
  - research: 1998-08 on, 1998-10 off, 2000-11 on, 2002-03 off, 2002-04 on, 2003-04 off, 2008-01 on, 2009-06 off, 2010-05 on, 2010-07 off, 2010-08 on, 2010-09 off, 2011-08 on, 2012-01 off, 2018-12 on, 2019-02 off, 2020-02 on, 2020-05 off, 2022-04 on, 2022-11 off, 2022-12 on, 2023-01 off
- **T2**: identical.
  - replay: 2000-05 on, 2000-11 off, 2006-09 on, 2007-03 off, 2008-09 on, 2009-03 off, 2009-05 on, 2009-11 off, 2011-02 on, 2011-08 off, 2011-09 on, 2012-03 off, 2012-10 on, 2013-04 off, 2019-11 on, 2020-05 off, 2020-12 on, 2021-06 off, 2022-01 on, 2022-07 off, 2023-03 on, 2023-09 off, 2025-12 on, 2026-06 off
  - research: 2000-05 on, 2000-11 off, 2006-09 on, 2007-03 off, 2008-09 on, 2009-03 off, 2009-05 on, 2009-11 off, 2011-02 on, 2011-08 off, 2011-09 on, 2012-03 off, 2012-10 on, 2013-04 off, 2019-11 on, 2020-05 off, 2020-12 on, 2021-06 off, 2022-01 on, 2022-07 off, 2023-03 on, 2023-09 off, 2025-12 on, 2026-06 off
- **T4**: identical.
  - replay: 1999-01 on, 2001-03 off
  - research: 1999-01 on, 2001-03 off

## Target weights

Phase 3 targets (SPMO/QUAL/growth/SGOV) of all 151 logged runs vs the research engine's targets for the same month: identical (within 1e-6).

## Data

- Runs logged: 151 over 369 months; runtime 4.8 s.
- Skipped triggers: T3: 369 months (1996-01..2026-09)
- Prices by proxy: ANET 1996-01..2014-05; AVGO 1996-01..2009-07; DUOL 1996-01..2021-06; FIG 1996-01..2025-06; NWSA 1996-01..2013-05; QUAL 1996-01..2013-06; SGOV 1996-01..2020-05; SHOP 1996-01..2015-04; SPMO 1996-01..2015-09; TSM 1996-01..1997-09
- T2 returns by proxy: 1996-01..2015-12
