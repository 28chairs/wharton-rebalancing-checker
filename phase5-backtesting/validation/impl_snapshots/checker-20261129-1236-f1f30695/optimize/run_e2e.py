"""End-to-end smoke run on real Phase 1 data (read-only for every other phase):
Phase 1 store/snapshot -> Phase 2 trigger_engine.evaluate -> states_from_engine ->
build_targets -> check_weights. Writes optimize/e2e_run_<asof>.json.

Usage: cd /workspace/wharton/checker && python3 -m optimize.run_e2e
"""
from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from trigger_engine import evaluate
from trigger_engine.inputs import HoldingsInputs
from trigger_engine.phase1 import inputs_from_store

from optimize import MVInputs, build_targets, check_weights, states_from_engine, to_phase4_targets

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "snapshots" / "latest"


def holdings_from_snapshot(path: Path):
    b, a_total, asof = {}, None, None
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            asof = asof or r["as_of"]
            if r["section"] == "A":
                a_total = float(r["market_value_usd"])
            elif r["section"] == "B" and r["ticker"] != "CASH":
                b[r["ticker"]] = float(r["market_value_usd"])
    return b, a_total, date.fromisoformat(asof)


def trailing_returns(path: Path, asof_month: str, n: int = 36):
    """Trailing monthly total returns (ret_m) for SPMO and QUAL up to asof_month, from Phase 1 monthly.csv."""
    rows = {}
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["ticker"] in ("SPMO", "QUAL") and r["month"] <= asof_month and r["ret_m"] not in ("", None):
                rows.setdefault(r["month"], {})[r["ticker"]] = float(r["ret_m"])
    months = sorted(m for m, v in rows.items() if len(v) == 2)[-n:]
    return [rows[m]["SPMO"] for m in months], [rows[m]["QUAL"] for m in months], months


def main():
    b, a_total, h_asof = holdings_from_snapshot(SNAP / "holdings.csv")
    inp = inputs_from_store(t3_csv=SNAP / "t3_inputs.csv", holdings=HoldingsInputs(b, a_total, h_asof))
    res = evaluate(inp)
    asof_month = res.as_of.isoformat()[:7]
    spmo, qual, months = trailing_returns(SNAP / "monthly.csv", asof_month)
    st = states_from_engine(res, t2_mv=MVInputs(spmo=spmo, qual=qual))
    tr = build_targets(st)
    chk = check_weights(tr.weights)
    out = {
        "asof_date": tr.asof_date.isoformat() if tr.asof_date else None, "run_date": tr.run_date.isoformat(),
        "engine": {"fired": res.fired, "changed": res.changed, "warnings": res.warnings,
                   "signals": {k: {"status": v.to_dict().get("status"), "reason": v.to_dict().get("reason")}
                               for k, v in res.signals.items()}},
        "states": {"t1_tier": st.t1_tier, "t2_active": st.t2_active, "t4_active": st.t4_active,
                   "t3": {k: vars(v) for k, v in st.t3.items()}},
        "mv_window": [months[0], months[-1], len(months)] if months else None,
        "targets": tr.to_dict(), "checks": chk, "phase4_targets": to_phase4_targets(tr),
        "holdings_asof": h_asof.isoformat(), "section_a_total": a_total,
    }
    p = Path(__file__).resolve().parent / f"e2e_run_{out['asof_date']}.json"
    p.write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps({k: out[k] for k in ("asof_date", "run_date", "states", "checks", "mv_window")}, indent=1, default=str))
    print("fired:", res.fired, "| warnings:", res.warnings)
    for k, v in out["engine"]["signals"].items():
        print(f"  {k}: {v['status']}: {v['reason']}")
    print("sleeves:", {k: round(v, 4) for k, v in tr.sleeves.items()})
    print("weights:", {k: round(v, 5) for k, v in tr.weights.items()})
    print("steps:", [s.description for s in tr.steps])
    print("notes:", tr.notes, "| mv:", {k: tr.mv_tilt.get(k) for k in ("status", "reason", "w_spmo_star", "tilt_raw", "tilt_capped")} if tr.mv_tilt else None)
    print("wrote", p)


if __name__ == "__main__":
    main()
