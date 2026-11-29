#!/usr/bin/env python3
"""Phase 5 validation runner.

  python3 run_validation.py                          # research engine (now)
  python3 run_validation.py --impl path/to/phase4.py # Phase 4 implementation (PHASE4_CONTRACT.md)
  python3 run_validation.py --groups full_period,episodes --quick   # subset; --quick skips MC + rolling

Writes results/<adapter>/comparison.csv, summary.md, trade_log_optimized.csv, run.json.
Exit code 0 iff every primary target that was run passes.
"""
import argparse, json, os, sys, time, datetime
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from harness import checks
from harness.adapters import ResearchAdapter, TargetsModuleAdapter
from harness.inputs import Inputs
from harness.research_env import drift_report
from harness.adapters import POLICIES

GROUPS = ["full_period", "oos_etf_2015", "episodes", "episode_data", "rolling_5y", "t5_mc"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--impl", help="Phase 4 module implementing PHASE4_CONTRACT.md")
    ap.add_argument("--checker", choices=["shipped", "research_match"],
                    help="run the built checker in /workspace/wharton/checker (Phase 1-3 decisions) with this profile")
    ap.add_argument("--groups", default=",".join(GROUPS))
    ap.add_argument("--quick", action="store_true", help="skip rolling_5y and t5_mc")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    groups = [g for g in a.groups.split(",") if not (a.quick and g in ("rolling_5y", "t5_mc"))]
    ref = json.load(open(os.path.join(HERE, "reference_targets.json")))
    targets = ref["targets"]
    if a.checker:
        from harness.checker_adapter import CheckerPipelineAdapter
        ad = CheckerPipelineAdapter(a.checker)
    else:
        ad = TargetsModuleAdapter(a.impl) if a.impl else ResearchAdapter()
    unsupported = [p for p in POLICIES if not getattr(ad, "supports", lambda _p: True)(p)]
    inp = Inputs(ad.monthly_returns() if hasattr(ad, "monthly_returns") else None)
    out_dir = a.out or os.path.join(HERE, "results", ad.name.replace("module:", "impl_").replace(".py", ""))
    os.makedirs(out_dir, exist_ok=True)
    rep, timing, notes = {}, {}, []
    for g in groups:
        t0 = time.time()
        if g == "full_period": rep.update(checks.full_period(ad, inp))
        elif g == "oos_etf_2015": rep.update(checks.oos_etf(ad, inp))
        elif g == "episodes": rep.update(checks.episodes(ad, inp))
        elif g == "episode_data": rep.update(checks.episode_data(ad, inp, targets))
        elif g == "rolling_5y": rep.update(checks.rolling(ad, inp, targets))
        elif g == "t5_mc":
            r = checks.t5(ad, inp)
            if "_skipped" in r: notes.append("t5_mc skipped: " + r["_skipped"])
            rep.update({k: v for k, v in r.items() if not k.startswith("_")})
        timing[g] = round(time.time() - t0, 1); print(f"[{g}] {timing[g]}s", flush=True)
    rep.pop("_runs", None)
    runs_full = rep.pop("_headline_runs", None)
    tl = rep.pop("_trade_log_optimized", None)
    if tl is not None: tl.round(4).to_csv(os.path.join(out_dir, "trade_log_optimized.csv"))
    gmap = {"full_period": ("headline_1996", "full_period", "full_period_is", "oos_2000_2026", "prd_acceptance"), "episodes": ("episodes", "episode_trades")}
    run_groups = set(sum([list(gmap.get(g, (g,))) for g in groups], []))
    rows = []
    for t in targets:
        if t["group"] not in run_groups: continue
        r = rep.get(t["id"], None)
        if r is None:
            diff = None
            toks = t["id"].split(".")
            status = "N/A" if any(u in toks for u in unsupported) else "NOT_RUN"
        elif isinstance(t["value"], str):
            diff = None; status = "PASS" if str(r) == t["value"] else "FAIL"
        else:
            diff = float(r) - t["value"]; status = "PASS" if abs(diff) <= t["tol"] + 1e-9 else "FAIL"
        cv = t.get("csv", {}).get("value")
        rows.append(dict(id=t["id"], group=t["group"], acceptance=t["acceptance"], target=t["value"], tol=t["tol"],
                         reproduced=r, diff=diff, status=status, csv_value=cv,
                         csv_abs_diff=(abs(float(r) - cv) if (cv is not None and r is not None and not isinstance(r, str)) else None),
                         source=f'{t["source"]["file"]}:{t["source"]["line"]}', quote=t["source"]["quote"]))
    df = pd.DataFrame(rows); df.to_csv(os.path.join(out_dir, "comparison.csv"), index=False)
    drift = drift_report(); drifted = [f"{k}:{f}" for k, f, ok in drift if not ok]
    prim = df[(df.acceptance == "primary") & (df.status != "N/A")]
    if unsupported: notes.append("policies not implemented by this adapter (targets marked N/A, excluded from verdict): " + ", ".join(unsupported))
    summ = df.groupby(["group", "acceptance", "status"]).size().unstack(fill_value=0)
    ok = (prim.status == "FAIL").sum() == 0 and (prim.status == "NOT_RUN").sum() == 0
    run = dict(adapter=ad.name, when=datetime.datetime.now().isoformat(timespec="seconds"), groups=groups, timing_s=timing,
               inputs=inp.source, code_hash=getattr(ad, "code_hash", None), checker_dir=getattr(ad, "dir", None), primary_pass=int((prim.status == "PASS").sum()), primary_total=len(prim),
               all_pass=int((df.status == "PASS").sum()), all_total=int((df.status != "N/A").sum()), drift=drifted, notes=notes, verdict="PASS" if ok else "FAIL")
    json.dump(run, open(os.path.join(out_dir, "run.json"), "w"), indent=1)
    write_summary(out_dir, df, run, summ)
    print(summ.to_string()); print(json.dumps({k: run[k] for k in ("verdict", "primary_pass", "primary_total", "all_pass", "all_total", "drift", "notes")}))
    from harness.phase6_export import export
    export(out_dir, rep, df, ad.name, runs_full)
    fails = df[~df.status.isin(["PASS", "N/A"])]
    if len(fails): print(fails[["id", "acceptance", "target", "reproduced", "status"]].to_string())
    sys.exit(0 if ok else 1)

def fmt(v):
    if v is None or (isinstance(v, float) and np.isnan(v)): return "—"
    if isinstance(v, str): return v
    return f"{v:.4f}" if abs(v) < 100 else f"{v:,.0f}"

def md_table(t):
    t = t.reset_index(); cols = [str(c) for c in t.columns]
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] +
                     ["| " + " | ".join(str(v) for v in r) + " |" for r in t.values])

def write_summary(out_dir, df, run, summ):
    L = [f"# Phase 5 validation — {run['adapter']}", "", f"Run {run['when']} (box local, America/Los_Angeles). Inputs: {run['inputs']}." + (f" Implementation code hash: {run['code_hash']}." if run.get('code_hash') else ""),
         f"**Verdict: {run['verdict']}** — primary {run['primary_pass']}/{run['primary_total']}, all {run['all_pass']}/{run['all_total']} within rounding.",
         f"Research drift vs snapshot manifest: {'none' if not run['drift'] else ', '.join(run['drift'])}.", ""]
    for n in run["notes"]: L.append(f"- Note: {n}")
    L += ["", "## Counts", "", md_table(summ), "",
          "## Primary targets", "", "| id | target | reproduced | status | source |", "|---|---|---|---|---|"]
    for _, r in df[df.acceptance == "primary"].iterrows():
        L.append(f"| {r.id} | {fmt(r.target)} | {fmt(r.reproduced)} | {r.status} | {r.source} |")
    bad = df[(~df.status.isin(["PASS", "N/A"])) & (df.acceptance == "secondary")]
    L += ["", "## Secondary targets not passing", ""] + (["None."] if bad.empty else
          ["| id | target | reproduced | diff | source |", "|---|---|---|---|---|"] +
          [f"| {r.id} | {fmt(r.target)} | {fmt(r.reproduced)} | {fmt(r['diff'])} | {r.source} |" for _, r in bad.iterrows()])
    num = df[df.csv_abs_diff.notna()]
    if len(num): L += ["", f"Max |reproduced − research CSV| over {len(num)} numeric targets: {num.csv_abs_diff.max():.3g}."]
    open(os.path.join(out_dir, "summary.md"), "w").write("\n".join(L) + "\n")

if __name__ == "__main__":
    main()
