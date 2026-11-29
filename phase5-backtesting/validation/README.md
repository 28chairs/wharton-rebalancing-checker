# Phase 5 — Backtesting and validation (Section B rebalancing checker)

Owner: Atlas. Spec: `../rebalancing-checker-prd.md` §11 Phase 5 (v3: report leads with Jan 1996–Sep 2026).
Research originals in `../backtest/` are never modified; `research_snapshot/` is a byte copy with a SHA-256
manifest. Every run reports drift between the snapshot, the live research code, the data, and the CSVs.

## Run
```
python3 build_targets.py                       # re-lock targets from the docs (quote-checked) -> reference_targets.json
python3 run_validation.py                      # research engine, all groups (~25 s)
python3 run_validation.py --quick              # skip rolling windows + Monte Carlo
python3 snapshot_checker.py                    # freeze the built checker code
CHECKER_DIR=impl_snapshots/<snap> python3 run_validation.py --checker research_match   # built checker
CHECKER_DIR=impl_snapshots/<snap> python3 run_validation.py --checker shipped
python3 run_validation.py --impl examples/research_as_phase4.py   # contract self-test
python3 sensitivity/probes.py                  # spec-interpretation probes
python3 sensitivity/t4_threshold.py            # T4 0.22 vs ln(1.25)
python3 publish_phase5_out.py                  # refresh /workspace/wharton/phase5_out (Phase 6 input); also runs phase5_generators.py (sweeps + T3)
```
Exit code 0 means every primary target passes. Outputs go to `results/<adapter>/`: `comparison.csv` (every target:
value, tolerance, reproduced, research-CSV value, doc line), `summary.md`, `run.json`, `trade_log_optimized.csv`,
and `phase6/` (Phase 6 input contract). The published Phase 6 input is `/workspace/wharton/phase5_out/`.

## Layout
- `reference_targets.json`: 441 targets (83 primary). Each one has a doc file, line and quote, re-verified on build.
  Groups: headline_1996, full_period (FULL/IS/OOS for 9 policies), prd_acceptance, oos_etf_2015, episodes,
  episode_trades, episode_data, rolling_5y, t5_mc.
- `harness/`: `replay.py` (portfolio replay + metrics, same formulas as the research), `adapters.py` (research, module),
  `checker_adapter.py` (built checker), `checks.py`, `mc.py` (T5 Monte Carlo), `inputs.py`, `phase6_export.py`.
- `PHASE4_CONTRACT.md`: the interface. `VARIANCE.md`: the variance write-up.
- "Within rounding" means |reproduced − doc| ≤ half a unit in the doc's last printed digit.
