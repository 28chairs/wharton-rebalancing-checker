# Wharton Global High School Investment Competition 2026–27: Rebalancing Checker

This repository holds the plans and code for our team's automated rebalancing checker. It covers the Section B portfolio of client Laura Gao.

> **Status (Nov 29, 2026):** work in progress. Phases 1–4 are partly built. Phase 5 currently holds the research backtest. Phase 6 report templates are running on the research results. This code is synced from the team's build as each phase moves forward.

## The project

- **Section A (Yin), the priority bucket:** Laura's \$300,000 deposit at the start of 2027, targeting about \$450,000 by January 2033. That takes about 7% a year: (450/300)^(1/6) − 1 ≈ 6.99%. Its on-track path is L_t = \$300,000 × 1.07^(t−2027), reaching about \$450,219 in 2033. In January 2033 the reserve moves entirely into SGOV to fund ten \$50,000 payments (2033–2042); \$450,000 is their value at a 2.5% T-bill yield (\$448,543), and the checker uses a more cautious \$458,112 (2% yield). Anything in Section A above the reserve goes to the facility contribution. The checker reads Section A but never trades it.
- **Section B (Yang):** the \$150,000 portfolio from the 2028 deposit.
  - SPMO 35%, QUAL 40%, and SGOV 5%.
  - A 20% growth sleeve with two halves:
    - **AI/IT (10%):** MSFT, AVGO, TSM, ANET
    - **Laura-aligned (10%):** ADBE, NWSA, ADSK, SHOP, FIG, SCHL, DUOL
- **What the checker does:** it rebalances Section B every quarter and tests six triggers. It recommends trades with reasons and logs each decision. A person approves before anything happens.
- **Guardrails:**
  - No withdrawals before 2033.
  - Sections A and B stay separate.
  - The only link between them is a one-time transfer from Section B to Section A in January 2033, made only if Section A falls short of the reserve. Section B does **not** top up Section A each year: from 2029 to 2032 the checker only watches and reports the gap.

## The six optimized triggers (in priority order)

1. **T5 Funding:** every January from 2029 to 2032, the checker watches Section A against its 7% path and the \$458,112 reserve. Each of those Januaries it flags a watch if Section A is below 95% of its path and a 5% forward projection falls short of the reserve; no money moves. In January 2033 only, it moves min(shortfall, B) from B to A. The cash is raised by selling down every overweight Section B holding proportionally — an **approved deviation** from the PRD's original SGOV-first order, signed off by Claire Huang on Nov 29, 2026 (SGOV-first remains an optional setting).
   - **Yearly top-up (proposed, not implemented):** an opt-in Trigger 5 setting that would move min(gap to that year's path, B) from B to A each January 2029–2032, defaulting to off. It is not in the code. Adding it would mean relaxing the no-withdrawals-before-2033 rule and re-running the funding simulations; the existing simulations found that early earmarking lowered the chance of fully funding the reserve (94.2% → 93.5%).
2. **T6 Glide path:** starting in Q4 2030, the targets move toward SPMO 10 / QUAL 50 / growth 5 / SGOV 35 by the research's monthly fraction, a = clip((m−33)/27, 0, 1), applied at quarter-ends. Q4 2030 is the first move (2/27); the January 2033 trade lands at 26/27 and the exact mix arrives the next quarter. A 10-equal-steps mode remains as a setting.
3. **T1 Correction:** when the S&P 500 closes a month 10% or more below its 52-week high, SGOV goes to 35%. At 15% or more below, it goes to 50%. The checker redeploys at the first month-end close above the 10-month moving average.
4. **T4 Tech valuation:** fires when tech's price-to-book relative to the market has a z-score above 2 and has risen more than 25% in 12 months. The growth sleeve is trimmed from 20% to 10% into QUAL, and it's restored when z falls below 0.5.
5. **T2 Momentum:** fires when SPMO trails the S&P 500 three months in a row by at least 1.5% in total. The checker shifts 10 points from SPMO to QUAL for 6 months. A mean-variance tilt, capped at 10 points, is logged alongside.
6. **T3 Fundamentals:** fires when a sleeve stock fails 2 of 3 tests: EPS down 10%, ROE down 3 points, or Debt/EBITDA up 0.5×. After a person confirms the cause, the position is halved into QUAL.

In the headline backtest (Section B proxy, January 1996–September 2026), the optimized triggers kept CAGR at 12.4% vs 12.4% for quarterly rebalancing alone, raised the Sharpe ratio from 0.69 to 0.78, and cut the maximum drawdown from −46.7% to −30.7%. Over the full-history reference (1965–2026) CAGR was 12.5% vs 12.4%, Sharpe rose from 0.55 to 0.62, and the maximum drawdown cut was the same (−46.7% to −30.7%). Full details are in [`docs/`](docs/).

## Layout

| Folder | Phase | Contents |
|---|---|---|
| [`phase1-data-pipeline/`](phase1-data-pipeline/) | 1. Data pipeline | `checker` package: price, fundamentals and tech P/B loaders, derived month-end series, data checks. See `DATA_FORMATS.md`. |
| [`phase2-trigger-engine/`](phase2-trigger-engine/) | 2. Trigger detection | `trigger_engine` package plus `config/thresholds.toml`, where every threshold lives. |
| [`phase3-optimization/`](phase3-optimization/) | 3. Optimization | `optimize` package: T2 shift and mean-variance tilt, T4 trim, T6 glide, T1 SGOV levels, T5 transfer, weight checks. |
| [`phase4-recommend-and-log/`](phase4-recommend-and-log/) | 4. Recommendations and log | `recommend` package: trade list, plain-English reasons, append-only decision log, approval step. |
| [`phase5-backtesting/`](phase5-backtesting/) | 5. Backtesting | `research-backtest/`: the research backtest scripts and result CSVs. Validation of the built checker will go here too. |
| [`phase6-report-integration/`](phase6-report-integration/) | 6. Report integration | `report/`: `tools/generate_report.py` builds CSV, Markdown, HTML and XLSX exports, the charts, a one-page trigger summary, the limits section, and `RUNBOOK.md`. The report leads with January 1996–September 2026. It runs on the research backtest until Phases 4 and 5 land. |
| [`docs/`](docs/) | Specs | PRD, market research, optimized triggers, portfolios, and the original brainstorm. |

## Setup

You need Python 3.11 or newer, because the code uses `tomllib`. Then install the dependencies:

```bash
pip install numpy pandas requests yfinance matplotlib pytest
```

## How to run each module

Run each command from inside its phase folder.

```bash
# Phase 1: data pipeline (library modules)
cd phase1-data-pipeline
python -c "import checker.prices, checker.fundamentals, checker.techpb, checker.derived"

# Phase 2: trigger engine (loads and validates config/thresholds.toml)
cd phase2-trigger-engine
python -c "from trigger_engine import config; print(config.DEFAULT_CONFIG_PATH)"

# Phase 3: optimization module tests (56 passing as of this sync)
cd phase3-optimization
python -m pytest -q

# Phase 4: recommendation and logging CLI
cd phase4-recommend-and-log
python -m recommend --help

# Phase 5: research backtest
# Data comes from the Ken French Data Library and Yahoo Finance.
# First edit the data path D in load.py.
cd phase5-backtesting/research-backtest
python results1.py

# Phase 6: report integration (add --phase4 DIR --phase5 DIR --strict once those land)
cd phase6-report-integration/report
python tools/generate_report.py
```

**Note:** some modules still point to the team's shared working folder, `/workspace/wharton/...`, for cached data. Running them elsewhere means changing those paths. Raw downloaded data isn't committed.

## Changes

- **Nov 29, 2026 — report window:** The Phase 6 report now leads with January 1996–September 2026. Headline figures, computed by running the research engine on that window (not typed in): optimized CAGR 12.4%, Sharpe 0.78, max drawdown −30.7%; baseline 12.4%, 0.69, −46.7%; original 12.0%, 0.67, −46.4%. The 1965–2026 run remains the full-history reference (optimized CAGR 12.5%, Sharpe 0.62, max drawdown −30.7%; baseline 12.4%, 0.55, −46.7%). The 2015+ real-ETF window is an appendix view, not the lead.
- **Trigger 5 Monte Carlo unchanged:** the cautious-case result stays at 88.7%, short of the 95% target. The simulation was not re-run or edited.
- **Trigger 6 glide (updated):** follows the research's monthly fraction a = clip((m−33)/27, 0, 1), applied at quarter-ends. Q4 2030 is the first move (2/27); the January 2033 trade lands at 26/27, and the exact 10/50/5/35 mix arrives the next quarter. A 10-equal-steps mode remains as a setting.
- **Trigger 5 transfer — approved deviation (Nov 29, 2026, signed off by Claire Huang):** the January 2033 transfer is raised by selling down every overweight Section B holding proportionally, instead of SGOV first as the PRD originally specified. SGOV-first remains an optional setting. Implemented in Phase 4 (`recommend/t5_funding.py`): setting `t5_funding` = `proportional_overweight` (default), `sgov_first`, or `full_rebalance` (old behavior).
- **Section B top-ups clarified (Nov 29, 2026):** Section B tops up Section A only once, in January 2033. A yearly top-up is documented as a proposed opt-in setting, default off, and is not implemented.
- **Phase 2 / Phase 3 split:** Phase 2 emits trigger states only (fired or not, with values and state). Phase 3 owns the target weights and conflict resolution.

---

Past performance does not guarantee future results. This is a student competition project, not investment advice.
