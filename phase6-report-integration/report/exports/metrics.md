# Backtest metrics (source: research-fallback)

| config | period | CAGR | Vol | Sharpe | Sortino | Max DD | Calmar | Turnover/yr | Events |
|---|---|---|---|---|---|---|---|---|---|
| Baseline (quarterly rebalance only) | HEADLINE 1996-01..2026-09 | 12.4% | 15.5% | 0.69 | 1.06 | −46.7% | 0.27 | 0.10 | 0 |
| T1 original (deploy SGOV, scaled 10-15%) | HEADLINE 1996-01..2026-09 | 12.4% | 15.8% | 0.68 | 1.04 | −48.3% | 0.26 | 0.14 | 23 |
| T1 optimized (defensive tiers + SMA re-entry) | HEADLINE 1996-01..2026-09 | 12.4% | 13.6% | 0.76 | 1.21 | −36.0% | 0.34 | 0.67 | 28 |
| T2 original (3 mo, shift 17.5 pts, exit on reversal) | HEADLINE 1996-01..2026-09 | 12.1% | 15.4% | 0.67 | 1.03 | −47.6% | 0.25 | 0.30 | 20 |
| T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold) | HEADLINE 1996-01..2026-09 | 12.3% | 15.4% | 0.69 | 1.06 | −46.1% | 0.27 | 0.24 | 24 |
| T4 original (z>2, trim 50%, exit z<1) | HEADLINE 1996-01..2026-09 | 12.3% | 15.3% | 0.69 | 1.06 | −44.2% | 0.28 | 0.12 | 4 |
| T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5) | HEADLINE 1996-01..2026-09 | 12.4% | 15.2% | 0.70 | 1.08 | −43.3% | 0.29 | 0.11 | 2 |
| Combined original (T1+T2+T4) | HEADLINE 1996-01..2026-09 | 12.0% | 15.5% | 0.67 | 1.01 | −46.4% | 0.26 | 0.37 | 44 |
| Combined optimized (T1+T2+T4) | HEADLINE 1996-01..2026-09 | 12.4% | 13.2% | 0.78 | 1.24 | −30.7% | 0.40 | 0.78 | 50 |
| Baseline (quarterly rebalance only) | FULL 1965-07..2026-09 | 12.4% | 15.6% | 0.55 | 0.83 | −46.7% | 0.27 | 0.09 | 0 |
| Baseline (quarterly rebalance only) | IS 1965-07..1999-12 | 14.6% | 16.1% | 0.54 | 0.82 | −43.3% | 0.34 | 0.09 | 0 |
| Baseline (quarterly rebalance only) | OOS 2000-01..2026-09 | 9.6% | 15.0% | 0.56 | 0.84 | −46.7% | 0.21 | 0.10 | 0 |
| T1 original (deploy SGOV, scaled 10-15%) | FULL 1965-07..2026-09 | 12.4% | 15.9% | 0.54 | 0.82 | −48.3% | 0.26 | 0.14 | 57 |
| T1 original (deploy SGOV, scaled 10-15%) | IS 1965-07..1999-12 | 14.7% | 16.3% | 0.54 | 0.82 | −45.1% | 0.33 | 0.14 | 36 |
| T1 original (deploy SGOV, scaled 10-15%) | OOS 2000-01..2026-09 | 9.6% | 15.4% | 0.55 | 0.82 | −48.3% | 0.20 | 0.14 | 21 |
| T1 optimized (defensive tiers + SMA re-entry) | FULL 1965-07..2026-09 | 12.5% | 13.7% | 0.61 | 0.93 | −36.0% | 0.35 | 0.68 | 58 |
| T1 optimized (defensive tiers + SMA re-entry) | IS 1965-07..1999-12 | 14.5% | 14.4% | 0.58 | 0.89 | −26.8% | 0.54 | 0.67 | 32 |
| T1 optimized (defensive tiers + SMA re-entry) | OOS 2000-01..2026-09 | 9.9% | 12.8% | 0.65 | 1.01 | −36.0% | 0.28 | 0.68 | 26 |
| T2 original (3 mo, shift 17.5 pts, exit on reversal) | FULL 1965-07..2026-09 | 12.2% | 15.6% | 0.54 | 0.81 | −47.6% | 0.26 | 0.34 | 46 |
| T2 original (3 mo, shift 17.5 pts, exit on reversal) | IS 1965-07..1999-12 | 14.5% | 16.0% | 0.54 | 0.81 | −43.3% | 0.34 | 0.34 | 26 |
| T2 original (3 mo, shift 17.5 pts, exit on reversal) | OOS 2000-01..2026-09 | 9.4% | 15.0% | 0.55 | 0.81 | −47.6% | 0.20 | 0.34 | 20 |
| T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold) | FULL 1965-07..2026-09 | 12.4% | 15.6% | 0.55 | 0.83 | −46.1% | 0.27 | 0.24 | 50 |
| T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold) | IS 1965-07..1999-12 | 14.6% | 16.0% | 0.54 | 0.82 | −43.3% | 0.34 | 0.23 | 26 |
| T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold) | OOS 2000-01..2026-09 | 9.6% | 15.0% | 0.56 | 0.84 | −46.1% | 0.21 | 0.26 | 24 |
| T4 original (z>2, trim 50%, exit z<1) | FULL 1965-07..2026-09 | 12.4% | 15.5% | 0.55 | 0.83 | −44.2% | 0.28 | 0.12 | 8 |
| T4 original (z>2, trim 50%, exit z<1) | IS 1965-07..1999-12 | 14.5% | 16.0% | 0.54 | 0.81 | −43.3% | 0.33 | 0.12 | 5 |
| T4 original (z>2, trim 50%, exit z<1) | OOS 2000-01..2026-09 | 9.7% | 14.9% | 0.57 | 0.86 | −44.2% | 0.22 | 0.13 | 3 |
| T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5) | FULL 1965-07..2026-09 | 12.5% | 15.5% | 0.56 | 0.85 | −43.3% | 0.29 | 0.11 | 6 |
| T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5) | IS 1965-07..1999-12 | 14.6% | 16.0% | 0.54 | 0.82 | −43.3% | 0.34 | 0.12 | 5 |
| T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5) | OOS 2000-01..2026-09 | 10.0% | 14.8% | 0.59 | 0.89 | −43.3% | 0.23 | 0.11 | 1 |
| Combined original (T1+T2+T4) | FULL 1965-07..2026-09 | 12.2% | 15.8% | 0.54 | 0.81 | −46.4% | 0.26 | 0.42 | 107 |
| Combined original (T1+T2+T4) | IS 1965-07..1999-12 | 14.5% | 16.2% | 0.53 | 0.80 | −45.1% | 0.32 | 0.43 | 66 |
| Combined original (T1+T2+T4) | OOS 2000-01..2026-09 | 9.5% | 15.2% | 0.55 | 0.81 | −46.4% | 0.20 | 0.41 | 41 |
| Combined optimized (T1+T2+T4) | FULL 1965-07..2026-09 | 12.5% | 13.5% | 0.62 | 0.95 | −30.7% | 0.41 | 0.81 | 104 |
| Combined optimized (T1+T2+T4) | IS 1965-07..1999-12 | 14.5% | 14.3% | 0.58 | 0.89 | −26.8% | 0.54 | 0.81 | 57 |
| Combined optimized (T1+T2+T4) | OOS 2000-01..2026-09 | 10.2% | 12.5% | 0.68 | 1.07 | −30.7% | 0.33 | 0.82 | 47 |
