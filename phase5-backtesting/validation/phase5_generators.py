#!/usr/bin/env python3
"""Phase 5 generators for the research-only report inputs (report/INPUT_SCHEMA.md "Phase 5 optional"):

  sweep_results.csv  research engine (research_snapshot/, byte copy of backtest/*.py), same grid as backtest/sweep.py
  sweep_t1def.csv    research engine, same grid as backtest/sweep2.py (T1 defend + SMA exit)
  t3_snapshot.csv    BUILT checker: Phase 1 t3_inputs (inputs/t3/, copied from checker/snapshots/2026-11-29/) evaluated
                     by Phase 2 trigger_engine.rules.evaluate_t3 from the checker snapshot (CHECKER_DIR), thresholds.toml
                     as shipped. Research columns kept (ticker,FY,EPS,EPS_prev,dEPS,ROE,dROE_pts,DebtEBITDA,dLev,n_fail)
                     plus checker detail columns.

Nothing is copied from backtest/*.csv. The grids are re-declared here (importing sweep.py would write into the cwd).
Usage: python3 phase5_generators.py [--out DIR] [--only sweep,sweep_t1def,t3]
"""
import os, sys, json, hashlib, argparse, itertools, datetime as dt, importlib, tomllib
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
from harness import research_env

P = {"IS": ("1965-07", "1999-12"), "OOS": ("2000-01", "2026-09"), "FULL": ("1965-07", "2026-09")}
T3_INPUT = os.path.join(H, "inputs", "t3", "t3_inputs_2026-11-29.csv")
T3_ORDER = "MSFT AVGO TSM ANET ADBE NWSA ADSK SHOP FIG SCHL DUOL".split()   # backtest/t3snap2.py order

def _sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

def _env():
    data, engine, _ = research_env.load()
    df = data.build_long(); sig = data.signals(df)
    return engine, df, sig

def _ev(engine, df, sig, cfg, keys, full_extra):
    row = {}
    for nm, (a, b) in P.items():
        r = engine.run(df, sig, cfg, a, b); m = engine.metrics(r["rets"], df["RF"])
        for k in keys: row[f"{nm}_{k}"] = m[k]
        if nm == "FULL":
            for k in full_extra: row[k] = m[k] if k in m else None
            row["turn"] = r["turnover"]; row["events"] = r["events"]
    return row

def gen_sweep(engine, df, sig):
    D = engine.default_cfg; ev = lambda c: _ev(engine, df, sig, c, ["CAGR", "Vol", "Sharpe", "MaxDD", "Calmar"], [])
    rows = []; b = ev(D()); b["name"] = "BASE"; rows.append(b)
    def add(c, name): r = ev(c); r["name"] = name; rows.append(r)
    for th, fr, ex in itertools.product([0.075, 0.10, 0.125, 0.15, 0.20], [0.5, 1.0], [0.02, 0.05]):
        c = D(); c["t1"] = dict(mode="deploy", th=th, frac=fr, exit="dd", exit_dd=ex); add(c, f"T1dep th{th} f{fr} exit{ex}")
    for ex in [0.02, 0.05]:
        c = D(); c["t1"] = dict(mode="deploy", scaled=(0.10, 0.15), exit="dd", exit_dd=ex); add(c, f"T1dep scaled10-15 exit{ex}")
    for th, cash, ex in itertools.product([0.10, 0.15, 0.20], [0.25, 0.50], ["dd", "sma"]):
        c = D(); c["t1"] = dict(mode="defend", th=th, def_cash=cash, exit=ex, exit_dd=0.05); add(c, f"T1def th{th} cash{cash} exit{ex}")
    for k, de, sh, ex in itertools.product([2, 3, 4], [0.0, 0.015, 0.03], [0.05, 0.10, 0.175, 0.35], ["k", "hold"]):
        c = D(); c["t2"] = dict(k=k, delta=de, shift=sh, exit=ex, hold=6); add(c, f"T2 k{k} d{de} s{sh} exit{ex}")
    for sh in [0.10, 0.175, 0.35]:
        c = D(); c["t2"] = dict(dm=True, shift=sh); add(c, f"T2DM bear24 s{sh}")
    for z, d12, tr, ze in itertools.product([1.5, 2.0, 2.5], [None, 0.22], [0.25, 0.5], [0.5, 1.0]):
        c = D(); c["t4"] = dict(z=z, d12=d12, trim=tr, zexit=ze); add(c, f"T4 z{z} d12{d12} trim{tr} zexit{ze}")
    cols = ["name"] + [f"{p}_{k}" for p in P for k in ["CAGR", "Vol", "Sharpe", "MaxDD", "Calmar"]] + ["turn", "events"]
    return pd.DataFrame(rows)[cols]

def gen_sweep_t1def(engine, df, sig):
    D = engine.default_cfg; rows = []
    for th, cash, es in itertools.product([0.075, 0.10, 0.125, 0.15, 0.20], [0.25, 0.35, 0.50, 0.65], [False, True]):
        c = D(); c["t1"] = dict(mode="defend", th=th, def_cash=cash, exit="sma", entry_sma=es)
        r = _ev(engine, df, sig, c, ["CAGR", "Sharpe", "MaxDD"], ["Vol"]); r["name"] = f"T1def th{th} cash{cash} sma-exit entrySMA{es}"; rows.append(r)
    cols = ["name"] + [f"{p}_{k}" for p in P for k in ["CAGR", "Sharpe", "MaxDD"]] + ["Vol", "turn", "events"]
    return pd.DataFrame(rows)[cols]

def gen_t3(checker_dir):
    if checker_dir not in sys.path: sys.path.insert(0, checker_dir)
    rules = importlib.import_module("trigger_engine.rules"); te_cfg = importlib.import_module("trigger_engine.config")
    p1 = importlib.import_module("trigger_engine.phase1"); state = importlib.import_module("trigger_engine.state")
    cfg = te_cfg.config_from_dict(tomllib.load(open(os.path.join(checker_dir, "config", "thresholds.toml"), "rb")), source_path="thresholds.toml")
    annual, quarterly = p1.load_t3_inputs(T3_INPUT)
    raw = pd.read_csv(T3_INPUT); raw = raw[raw.basis == "annual"].set_index("ticker")
    sig = json.load(open(os.path.join(H, "inputs", "t3", "signals_latest_2026-11-29.json")))   # same Phase 1 snapshot as T3_INPUT
    as_of = dt.date.fromisoformat(sig["latest_complete_month"]["asof_date"])   # Phase 1 data date (last trading day)
    out = rules.evaluate_t3(annual, {}, state.T3State(), cfg, as_of, quarterly=quarterly)
    names = out.result.values["names"]
    rows = []
    for t in T3_ORDER:
        f = annual.get(t); info = names.get(t, {}); tests = info.get("tests", {}) or {}
        nz = lambda v: np.nan if v is None else v
        rows.append(dict(ticker=t, FY=raw.loc[t, "period_end"] if t in raw.index else None,
                         EPS=nz(f.eps_latest) if f else np.nan, EPS_prev=nz(f.eps_year_ago) if f else np.nan,
                         dEPS=raw.loc[t, "eps_change"] if t in raw.index else np.nan,
                         ROE=nz(f.roe_latest) if f else np.nan, dROE_pts=raw.loc[t, "roe_change_pts"] if t in raw.index else np.nan,
                         DebtEBITDA=nz(f.debt_ebitda_latest) if f else np.nan,
                         dLev=raw.loc[t, "debt_ebitda_change"] if t in raw.index else np.nan,
                         n_fail=int(sum(v is True for v in tests.values())),
                         n_evaluable=int(sum(v is not None for v in tests.values())),
                         failed_tests=";".join(k for k, v in tests.items() if v is True),
                         not_evaluable=";".join(k for k, v in tests.items() if v is None),
                         checker_outcome=info.get("outcome"), filing_date=raw.loc[t, "filing_date"] if t in raw.index else None,
                         asof_date=as_of.isoformat()))
    return pd.DataFrame(rows), dict(as_of=as_of.isoformat(), names_fired=[r["ticker"] for r in rows if r["checker_outcome"] == "fired"])

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="/workspace/wharton/phase5_out")
    ap.add_argument("--only", default="sweep,sweep_t1def,t3"); ap.add_argument("--checker-dir", default=os.environ.get("CHECKER_DIR"))
    a = ap.parse_args(argv); only = set(a.only.split(",")); os.makedirs(a.out, exist_ok=True)
    prov = {"generated_at": dt.datetime.now().isoformat(timespec="seconds"), "files": {}}
    if only & {"sweep", "sweep_t1def"}:
        engine, df, sig = _env()
        man = json.load(open(os.path.join(research_env.SNAP, "MANIFEST.json")))
        src = {"engine": "research engine (validation/research_snapshot, byte copy of backtest/*.py)",
               "research_snapshot_code_sha256": {k: man["code"][k][:12] for k in ("engine.py", "data.py") if k in man["code"]}}
        if "sweep" in only:
            gen_sweep(engine, df, sig).to_csv(f"{a.out}/sweep_results.csv", index=False)
            prov["files"]["sweep_results.csv"] = dict(src, grid="backtest/sweep.py (re-declared in phase5_generators.gen_sweep)")
        if "sweep_t1def" in only:
            gen_sweep_t1def(engine, df, sig).to_csv(f"{a.out}/sweep_t1def.csv", index=False)
            prov["files"]["sweep_t1def.csv"] = dict(src, grid="backtest/sweep2.py (re-declared in phase5_generators.gen_sweep_t1def)")
    if "t3" in only:
        cd = a.checker_dir
        if not cd:
            snaps = sorted(d for d in os.listdir(os.path.join(H, "impl_snapshots")) if d.startswith("checker-"))
            cd = os.path.join(H, "impl_snapshots", snaps[-1])
        t3, meta = gen_t3(cd); t3.to_csv(f"{a.out}/t3_snapshot.csv", index=False)
        prov["files"]["t3_snapshot.csv"] = {"engine": "built checker Phase 2 trigger_engine.rules.evaluate_t3 (thresholds.toml as shipped)",
                                            "checker_snapshot": os.path.basename(cd), "phase1_input": os.path.relpath(T3_INPUT, H),
                                            "phase1_input_sha256": _sha(T3_INPUT)[:12],
                                            "phase1_input_origin": "checker/snapshots/2026-11-29/t3_inputs.csv", **meta}
    pj = os.path.join(a.out, "provenance_generated.json")
    old = json.load(open(pj)) if os.path.exists(pj) else {"files": {}}
    old["files"].update(prov["files"]); old["generated_at"] = prov["generated_at"]
    json.dump(old, open(pj, "w"), indent=1)
    print(json.dumps(prov, indent=1))

if __name__ == "__main__":
    main()
