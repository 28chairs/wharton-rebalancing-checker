# Wharton Global High School Investment Competition 2026–27: Rebalancing Checker

This repository holds the planning documents for our team's automated rebalancing checker for client Laura Gao's portfolio.

- **Section A (Yin)** is the \$300,000 portfolio starting in 2027. It is meant to grow to about \$450,000 by 2033, then hold an SGOV reserve for the 2033–2042 commitments.
- **Section B (Yang)** is the \$150,000 portfolio from the 2028 deposit: SPMO 35%, QUAL 40%, a 20% targeted growth sleeve (10% AI/IT, 10% Laura-aligned), and SGOV 5%.
- **The checker covers Section B only.** It tests six optimized triggers (market correction, momentum, fundamentals, tech valuation, Section A funding, and the glide path), then recommends trades with reasons and logs them for the report. The two sections stay separate. The only link is a one-time internal transfer in January 2033 if Section A is short.
- **Backtest, Section B proxy, 1965–2026:** the optimized triggers raised the Sharpe ratio from 0.55 to 0.62 and cut the maximum drawdown from −46.7% to −30.7% compared with quarterly rebalancing alone. CAGR stayed about the same (12.5% vs 12.4%).

## Documents

| File | What it is |
|---|---|
| [`docs/01-prd-rebalancing-checker.md`](docs/01-prd-rebalancing-checker.md) | Product requirements and the six-phase build plan |
| [`docs/02-trigger-market-research.md`](docs/02-trigger-market-research.md) | Market episodes studied and the reasoning for each trigger change |
| [`docs/03-optimized-triggers.md`](docs/03-optimized-triggers.md) | Optimized trigger set, conflict rules, and backtest results |
| [`docs/04-portfolios-section-a-yin-section-b-yang.md`](docs/04-portfolios-section-a-yin-section-b-yang.md) | Section A and Section B allocations and the growth sleeve |
| [`docs/05-brainstorm-six-triggers-and-equations.md`](docs/05-brainstorm-six-triggers-and-equations.md) | Original brainstorm: the six triggers with their equations and optimizations |
| [`docs/assets/trigger-backtest-chart.png`](docs/assets/trigger-backtest-chart.png) | Backtest chart: growth, drawdown, and SGOV weight |

Past performance does not guarantee future results. This is a student competition project, not investment advice.
