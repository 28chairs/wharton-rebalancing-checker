#!/usr/bin/env python3
"""Freeze the live checker code (/workspace/wharton/checker is being edited by Phases 1-4) so a
validation run is reproducible:  python3 snapshot_checker.py  -> prints the snapshot dir.
Then:  CHECKER_DIR=<dir> python3 run_validation.py --checker research_match|shipped
"""
import hashlib, os, shutil, sys, datetime, subprocess
SRC = "/workspace/wharton/checker"; HERE = os.path.dirname(os.path.abspath(__file__))
h = hashlib.sha256(); files = []
for sub in ("trigger_engine", "optimize", "config", "checker", "recommend"):
    for root, dirs, fs in os.walk(os.path.join(SRC, sub)):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "tests")]
        for f in sorted(fs):
            if f.endswith((".py", ".toml")): files.append(os.path.join(root, f))
files.append(os.path.join(SRC, "store", "signals_monthly.csv"))
for f in sorted(files): h.update(open(f, "rb").read())
tag = datetime.datetime.now().strftime("%Y%m%d-%H%M") + "-" + h.hexdigest()[:8]
dst = os.path.join(HERE, "impl_snapshots", "checker-" + tag)
for f in files:
    t = os.path.join(dst, os.path.relpath(f, SRC)); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy2(f, t)
r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import trigger_engine.engine, optimize, recommend", dst],
                   capture_output=True, text=True)
print(dst); print("import check:", "ok" if r.returncode == 0 else r.stderr[-500:])
