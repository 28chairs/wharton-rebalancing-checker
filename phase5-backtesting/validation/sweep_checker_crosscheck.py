#!/usr/bin/env python3
"""Cross-check: sweep rows whose settings equal the built checker's (thresholds.toml) vs the checker pipeline.
The checker can only run its own shipped settings, so only these rows are checkable. Writes results/sweep_checker_crosscheck.csv.
Usage: CHECKER_DIR=<snapshot> python3 sweep_checker_crosscheck.py [sweep_results.csv]"""
import sys, os
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import pandas as pd
from harness.checker_adapter import CheckerPipelineAdapter
from harness.inputs import Inputs
from harness.replay import metrics
src = sys.argv[1] if len(sys.argv) > 1 else "/workspace/wharton/phase5_out/sweep_results.csv"
inp = Inputs(); ca = CheckerPipelineAdapter("shipped"); sw = pd.read_csv(src).set_index("name")
P = {"IS": ("1965-07", "1999-12"), "OOS": ("2000-01", "2026-09"), "FULL": ("1965-07", "2026-09")}
rows = []
for pol, row in [("baseline", "BASE"), ("t2_optimized", "T2 k3 d0.015 s0.1 exithold"), ("t4_optimized", "T4 z2.0 d120.22 trim0.5 zexit0.5")]:
    for p, (a, b) in P.items():
        r = ca.run(inp, pol, a, b); m = metrics(r["rets"], inp.df["RF"])
        for k in ["CAGR", "Vol", "Sharpe", "MaxDD", "Calmar"]:
            rows.append(dict(sweep_row=row, checker_policy=pol, metric=f"{p}_{k}", sweep=sw.loc[row, f"{p}_{k}"], checker=m[k],
                             abs_diff=abs(sw.loc[row, f"{p}_{k}"] - m[k])))
d = pd.DataFrame(rows); d.to_csv(os.path.join(H, "results", "sweep_checker_crosscheck.csv"), index=False)
print(d.groupby("sweep_row").abs_diff.max().to_string()); print("checker snapshot:", ca.dir, "code hash", ca.code_hash)
