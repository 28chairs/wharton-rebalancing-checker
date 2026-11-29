# Phase 5 ⇄ checker interface

Phase 5 validates **decisions** (month-end target weights + whether to rebalance). Dollar/share trade
lists and the decision log (Phase 4 `recommend/`) sit on top and do not change the backtest numbers.

## Option A — built checker in `/workspace/wharton/checker` (already wired)
`harness/checker_adapter.py` replays the real code month by month from a fresh state:
Phase 1 `store/signals_monthly.csv` (T1, T4 inputs) → Phase 2 `trigger_engine.engine.evaluate` →
Phase 3 `optimize.states_from_engine` / `build_targets` → sleeve weights → `harness/replay.py`.
T2's monthly returns come from the research spliced MOM/MKT series (Phase 1 only has real-ETF months).

```
python3 snapshot_checker.py                       # freeze the live code (it is still being edited)
CHECKER_DIR=<snapshot dir> python3 run_validation.py --checker shipped          # thresholds.toml as checked in
CHECKER_DIR=<snapshot dir> python3 run_validation.py --checker research_match   # research conventions
```
The adapter only covers baseline / optimized / t1_ t2_ t4_optimized. The *original* trigger set is research-only, so those targets show N/A.

## Option B — any module with `generate_targets` (`--impl path.py`)
```python
def generate_targets(policy, start, end, variant="spliced", glide=None) -> pandas.DataFrame:
    # policy  : baseline | optimized | t1_optimized | t2_optimized | t4_optimized (| original ...)
    # start/end: 'YYYY-MM', inclusive; the checker starts from a FRESH state at `start`
    # variant : spliced | etf_qqq | etf_basket   (signals are the same; only the replay returns differ)
    # glide   : None or {"end": [spmo, qual, growth, sgov], "start_month": 33, "end_month": 60}
    #           (month k of a 5-year window counts as calendar 2028-01 + k)
    # returns : index 'YYYY-MM' (one row per month), columns MOM, QUAL, GRO, CASH (>=0, sum 1; decided at
    #           that month-end close), rebalance (bool: quarter-end or trigger state change), state (str, optional)
def glide_weights(m) -> [spmo, qual, growth, sgov]   # optional, T5 Monte Carlo, m = 0..59 from 2028-01
def t5_transfer(A, B, R) -> float                     # optional, T5 Monte Carlo, January 2033
def monthly_returns() -> DataFrame                    # optional Phase 1 series MOM QUAL GRO CASH MKT RF (monthly Period index)
```
`examples/research_as_phase4.py` is a working reference implementation (it reproduces all 441 targets through this path).
