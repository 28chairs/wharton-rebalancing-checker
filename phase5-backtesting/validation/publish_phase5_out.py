#!/usr/bin/env python3
"""Publish /workspace/wharton/phase5_out/ for Phase 6 (report/INPUT_SCHEMA.md).

metrics / timeseries / episodes / etf_era / glide / t5_mc: research engine run (results/research/phase6/),
  which reproduces every doc target and is the only source that also has the *original* trigger set.
validation.csv: checker_value = the BUILT checker with thresholds.toml as checked in (results/checker_shipped);
  extra columns give the research-convention profile and the research-engine value.
t3_snapshot / sweep_results / sweep_t1def: regenerated here by phase5_generators.py (sweeps: research engine snapshot;
  T3: built checker Phase 2 on the Phase 1 t3_inputs snapshot). Never copied from backtest/.
Run after: run_validation.py, and run_validation.py --checker shipped / research_match.
"""
import os, sys, json, glob, hashlib, shutil, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); OUT = "/workspace/wharton/phase5_out"; R = os.path.join(H, "results")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(f"{R}/research/phase6"):
    if f != "validation.csv": shutil.copy2(f"{R}/research/phase6/{f}", OUT)
base = pd.read_csv(f"{R}/research/phase6/validation.csv")[["trigger", "metric"]]
C = {k: pd.read_csv(f"{R}/{k}/comparison.csv").set_index("id") for k in ("research", "checker_shipped", "checker_research_match") if os.path.exists(f"{R}/{k}/comparison.csv")}
rows = []
for _, b in base.iterrows():
    r = C["research"].loc[b.metric]
    sh = C.get("checker_shipped"); rm = C.get("checker_research_match")
    v = lambda c: (c.loc[b.metric, "reproduced"] if c is not None and b.metric in c.index else None)
    st = lambda c: (c.loc[b.metric, "status"] if c is not None and b.metric in c.index else "NOT_RUN")
    rows.append(dict(trigger=b.trigger, metric=b.metric, research_value=r.target, checker_value=v(sh), **{"pass": st(sh) == "PASS"},
                     tolerance=r.tol, checker_profile="shipped (config/thresholds.toml as checked in)",
                     checker_value_research_match=v(rm), pass_research_match=st(rm) == "PASS",
                     research_engine_value=r.reproduced, research_engine_pass=r.status == "PASS", source=r.source))
pd.DataFrame(rows).to_csv(f"{OUT}/validation.csv", index=False)

def _checker_hash(d):   # same as harness.checker_adapter.CheckerPipelineAdapter._hash
    h = hashlib.sha256()
    for sub in ("trigger_engine", "optimize", "config", "checker", "recommend"):
        for root, _, files in sorted(os.walk(os.path.join(d, sub))):
            if "__pycache__" in root or "/tests" in root: continue
            for f in sorted(files):
                if f.endswith((".py", ".toml")): h.update(open(os.path.join(root, f), "rb").read())
    h.update(open(os.path.join(d, "store", "signals_monthly.csv"), "rb").read())
    return h.hexdigest()[:12]

def _checker_run(k):
    p = f"{R}/{k}/run.json"
    if not os.path.exists(p): return None
    run = json.load(open(p)); d = run.get("checker_dir")
    if not d:   # older run.json: find the snapshot with the same code hash
        d = next((s for s in sorted(glob.glob(f"{H}/impl_snapshots/checker-*"), reverse=True) if _checker_hash(s) == run.get("code_hash")), None)
    run["checker_dir"] = d; return run

shipped, rmatch = _checker_run("checker_shipped"), _checker_run("checker_research_match")
snap = shipped["checker_dir"] if shipped else None

# research-only report inputs, regenerated (not copied)
sys.path.insert(0, H); import phase5_generators
phase5_generators.main(["--out", OUT] + (["--checker-dir", snap] if snap else []))

# T3 rows for validation.csv: built checker (t3_snapshot.csv just generated) vs the research yfinance snapshot (read only)
rt3 = pd.read_csv("/workspace/wharton/backtest/t3_snapshot.csv"); ct3 = pd.read_csv(f"{OUT}/t3_snapshot.csv")
names = lambda d, q: ";".join(sorted(d[q(d.n_fail)].ticker))
vrows = []
for metric, q in (("t3_snapshot.act_names_n_fail_ge_2", lambda n: n >= 2), ("t3_snapshot.watch_names_n_fail_eq_1", lambda n: n == 1)):
    a, b = names(rt3, q), names(ct3, q)
    vrows.append(dict(trigger="T3", metric=metric, research_value=a, checker_value=b, **{"pass": a == b}, tolerance="exact",
                      checker_profile="shipped (config/thresholds.toml as checked in)", checker_value_research_match=b,
                      pass_research_match=a == b, research_engine_value=None, research_engine_pass=None,
                      source="backtest/t3_snapshot.csv (research, t3snap2.py) vs phase5_out/t3_snapshot.csv (checker Phase 2 evaluate_t3)"))
m = rt3.set_index("ticker").n_fail.reindex(ct3.ticker).values == ct3.n_fail.values
vrows.append(dict(trigger="T3", metric="t3_snapshot.n_fail_tickers_matching", research_value=len(rt3), checker_value=int(m.sum()),
                  **{"pass": bool(m.all()) and len(rt3) == len(ct3)}, tolerance="exact", checker_profile="shipped (config/thresholds.toml as checked in)",
                  checker_value_research_match=int(m.sum()), pass_research_match=bool(m.all()), research_engine_value=None,
                  research_engine_pass=None, source="per-ticker n_fail, same files"))
pd.concat([pd.read_csv(f"{OUT}/validation.csv"), pd.DataFrame(vrows)], ignore_index=True).to_csv(f"{OUT}/validation.csv", index=False)

def _line(k, run):
    if not run: return f"- {k}: not run"
    return (f"- {k}: {run['primary_pass']}/{run['primary_total']} primary, {run['all_pass']}/{run['all_total']} checker-applicable targets, "
            f"verdict {run['verdict']} (run {run['when']} PT, code hash {run['code_hash']})")
snap_rel = os.path.relpath(snap, os.path.dirname(H)) if snap else "unknown"
readme = (__doc__ + "\nGenerated by /workspace/wharton/validation/publish_phase5_out.py\n\n"
          f"Checker code validated: `{snap_rel}`\n" + _line("shipped", shipped) + "\n" + _line("research_match", rmatch) + "\n"
          "See `validation/VARIANCE.md`. Generator provenance: `provenance_generated.json`.\n")
open(f"{OUT}/README.md", "w").write(readme)
print(pd.DataFrame(rows)[["trigger", "metric", "research_value", "checker_value", "pass", "pass_research_match"]].to_string())
