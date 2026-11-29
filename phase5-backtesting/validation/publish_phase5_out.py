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

# ---------------- Phase 4 historical replay (Jimmy): decision log + trade log + variance vs the research engine
import subprocess
REPLAY_SRC = {"decision_log.csv": "/workspace/wharton/checker/recommend/phase4-replay/decision_log.csv",
              "decision_log_replay_1996_2026.jsonl": "/workspace/wharton/checker/recommend/replay/decision_log_replay_1996_2026.jsonl",
              "replay_vs_research.md": "/workspace/wharton/checker/recommend/replay/replay_vs_research.md",
              "phase1_monthly.csv": "/workspace/wharton/checker/snapshots/latest/monthly.csv"}
FULL_EXPORT = "/workspace/wharton/checker/recommend/phase4-export/decision_log_replay_1996_2026.csv"
RIN = os.path.join(H, "inputs", "phase4_replay"); os.makedirs(RIN, exist_ok=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
for f, src in REPLAY_SRC.items():          # read-only copies; Jimmy's files are never written
    shutil.copy2(src, os.path.join(RIN, f))
assert sha(REPLAY_SRC["decision_log.csv"]) == sha(FULL_EXPORT), "phase4-replay/decision_log.csv differs from the full replay export"
subprocess.run([sys.executable, os.path.join(H, "phase4_replay", "compare_replay.py")], check=True, stdout=subprocess.DEVNULL)
RR = os.path.join(R, "phase4_replay"); rsum = json.load(open(f"{RR}/summary.json")); lad = pd.read_csv(f"{RR}/decomposition.csv").set_index("step")
shutil.copy2(os.path.join(RIN, "decision_log.csv"), f"{OUT}/decision_log.csv")
dl = pd.read_csv(f"{OUT}/decision_log.csv")
tl = dl[["run_date", "asof_date", "run_id", "trade_ticker", "trade_side", "shares", "amount_usd", "from_weight", "to_weight", "section_b_value", "trade_kind"]].copy()
tl.insert(2, "month", tl.asof_date.str[:7])
tl["sleeve"] = tl.trade_ticker.map(lambda t: {"SPMO": "SPMO", "QUAL": "QUAL", "SGOV": "SGOV"}.get(t, "GROWTH"))
tl["signed_pct_nav"] = (tl.trade_side.map({"BUY": 1, "SELL": -1}) * tl.amount_usd / tl.section_b_value)
tl["source"] = "Phase 4 historical replay (simulation), checker/recommend/phase4-replay/decision_log.csv"
tl.to_csv(f"{OUT}/trade_log.csv", index=False)
m = rsum["metrics"]
var = pd.DataFrame([dict(item=k, CAGR=r.CAGR, Sharpe=r.Sharpe, MaxDD=r.MaxDD, peak=r.peak, trough=r.trough, note=r.note) for k, r in lad.iterrows()])
var.to_csv(f"{OUT}/replay_variance.csv", index=False)
L4, L5 = lad.loc["L4 + single growth names (vs QQQ/BusEq)"], lad.loc["L5 replay as logged (whole shares, $100 min, SGOV sweep)"]
TOL = {"CAGR": 0.0005, "Sharpe": 0.005, "MaxDD": 0.0005}
rv = []
for k in ("CAGR", "Sharpe", "MaxDD"):
    rv.append(dict(trigger="combined", metric=f"phase4_replay_1996_2026.like_for_like.{k}", research_value=round(float(L4[k]), 6), checker_value=float(L5[k]),
                   **{"pass": abs(L5[k] - L4[k]) <= TOL[k]}, tolerance=TOL[k], checker_profile="Phase 4 historical replay (whole shares, $100 min, no costs)",
                   checker_value_research_match=None, pass_research_match=None, research_engine_value=float(L4[k]), research_engine_pass=None,
                   source="research engine rules on the replay's own prices/run dates/targets (fractional, no costs) vs replay NAV; results/phase4_replay/decomposition.csv"))
for t in ("T1", "T2", "T4"):
    ok = rsum["triggers_identical"][t]
    rv.append(dict(trigger=t, metric=f"phase4_replay_1996_2026.{t}_state_change_months", research_value="identical sequence", checker_value="identical" if ok else "differs",
                   **{"pass": ok}, tolerance="exact", checker_profile="Phase 4 historical replay", checker_value_research_match=None, pass_research_match=None,
                   research_engine_value=None, research_engine_pass=None, source="results/phase4_replay/triggers.csv"))
rv.append(dict(trigger="combined", metric="phase4_replay_1996_2026.targets_max_abs_diff_151_runs", research_value=0.0, checker_value=rsum["targets_max_abs_diff"],
               **{"pass": rsum["targets_max_abs_diff"] <= 1e-6}, tolerance=1e-6, checker_profile="Phase 4 historical replay", checker_value_research_match=None,
               pass_research_match=None, research_engine_value=None, research_engine_pass=None, source="results/phase4_replay/targets.csv"))
pd.concat([pd.read_csv(f"{OUT}/validation.csv"), pd.DataFrame(rv)], ignore_index=True).to_csv(f"{OUT}/validation.csv", index=False)
pj = f"{OUT}/provenance_generated.json"; prov = json.load(open(pj))
prov["files"]["decision_log.csv"] = {"source": "Phase 4 historical replay (Jimmy), byte copy of checker/recommend/phase4-replay/decision_log.csv",
                                     "sha256": sha(f"{OUT}/decision_log.csv")[:12], "equals_full_export": FULL_EXPORT, "rows": int(len(dl)),
                                     "runs": int(dl.run_id.nunique()), "rebuild": "cd /workspace/wharton/checker && /workspace/venv/bin/python -m recommend replay --overwrite (not run by Phase 5)"}
prov["files"]["trade_log.csv"] = {"source": "derived from decision_log.csv (replay trade rows) by publish_phase5_out.py", "rows": int(len(tl))}
prov["files"]["replay_variance.csv"] = {"source": "validation/phase4_replay/compare_replay.py (independent rebuild of NAV/prices; research_snapshot engine)",
                                        "inputs_sha256": rsum["inputs"]}
json.dump(prov, open(pj, "w"), indent=1)
pm, rm = m["replay"], m["research_optimized"]
replay_md = (f"\n## Headline decision\nThe report headline stays on the reference (research engine = documents) numbers, HEADLINE 1996-01..2026-09: "
             f"optimized CAGR {rm['CAGR']:.1%}, Sharpe {rm['Sharpe']:.2f}, max DD {rm['MaxDD']:.1%}. The Phase 4 historical replay is shown as the checker's "
             f"Phase 4 reproduction, with its variance: CAGR {pm['CAGR']:.1%}, Sharpe {pm['Sharpe']:.2f}, max DD {pm['MaxDD']:.1%} "
             f"(`replay_variance.csv`, `validation/VARIANCE.md` section 7). Reason: the replay's growth sleeve holds today's 11 names back to 1996 "
             f"(hindsight selection), so its higher return is not evidence for the strategy.\n\n"
             f"## Phase 4 replay files\n- `decision_log.csv`: byte copy of `checker/recommend/phase4-replay/decision_log.csv` ({len(dl)} rows, {dl.run_id.nunique()} runs); "
             f"pass `--phase4 /workspace/wharton/checker/recommend/phase4-replay` to the report.\n- `trade_log.csv`: one row per replay trade with sleeve and signed % of NAV.\n"
             f"- `replay_variance.csv`: step-by-step reconciliation, research engine to replay.\n")

def _line(k, run):
    if not run: return f"- {k}: not run"
    return (f"- {k}: {run['primary_pass']}/{run['primary_total']} primary, {run['all_pass']}/{run['all_total']} checker-applicable targets, "
            f"verdict {run['verdict']} (run {run['when']} PT, code hash {run['code_hash']})")
snap_rel = os.path.relpath(snap, os.path.dirname(H)) if snap else "unknown"
readme = (__doc__ + "\nGenerated by /workspace/wharton/validation/publish_phase5_out.py\n\n"
          f"Checker code validated: `{snap_rel}`\n" + _line("shipped", shipped) + "\n" + _line("research_match", rmatch) + "\n"
          "See `validation/VARIANCE.md`. Generator provenance: `provenance_generated.json`.\n" + replay_md)
open(f"{OUT}/README.md", "w").write(readme)
print(pd.DataFrame(rows)[["trigger", "metric", "research_value", "checker_value", "pass", "pass_research_match"]].to_string())
