"""Adapters to the neighbouring phases. Duck-typed: nothing from trigger_engine/ or
recommend/ is imported, so this module works while those phases are still changing.

  Phase 2 -> Phase 3:  states_from_engine(EngineResult | EngineState | dict, asof_date=None, run_date=...)
  Phase 3 -> Phase 4:  to_phase4_targets(TargetResult, transfer_plan=None)
                       -> dict accepted by recommend.contract.TargetWeights.from_dict
                       phase4_run_fields(TargetResult) -> {"run_date": ...} for RunInput
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from .config import get_cfg
from .dates import to_date
from .schema import MVInputs, T3Name, TargetResult, TriggerStates
from .targets import glide_total_steps

# trigger_engine/state.py T1 stages -> tier
T1_STAGE_TO_TIER = {"normal": 0, "defensive": 1, "escalated": 2}


def _d(obj: Any) -> dict:
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return dict(obj)


def states_from_engine(engine: Any, asof_date: Optional[date] = None, *, run_date: Optional[date] = None,
                       t2_mv: Optional[MVInputs] = None, t6_step: Optional[int] = None,
                       inputs: Optional[dict] = None, as_of: Optional[date] = None) -> TriggerStates:
    """Build TriggerStates from Phase 2 output.

    `engine` may be an EngineResult (or its to_dict(): has "as_of" and "state") or an
    EngineState (or its dict: has "last_as_of"). Phase 2's as_of / last_as_of IS the data
    date, so it maps to asof_date. An explicit asof_date must agree with it. run_date (the
    trade date, Phase 4 RunInput.run_date) is optional; without it the trade date is
    asof_date + 1 day. `as_of=` is the deprecated alias of run_date (old meaning).

    T3 cuts: review "confirmed" -> applied; "pending" -> reported, not applied;
    "rejected" -> ignored. fails = len(failed_tests); cut_fraction taken from the engine.
    """
    d = _d(engine)
    if "state" in d and isinstance(d["state"], dict):
        engine_asof, d = d.get("as_of"), d["state"]
    else:
        engine_asof = d.get("last_as_of")
    engine_asof = to_date(engine_asof)
    asof_date = to_date(asof_date)
    if asof_date is not None and engine_asof is not None and asof_date != engine_asof:
        raise ValueError(f"asof_date {asof_date} != Phase 2 as_of {engine_asof}")
    asof_date = asof_date or engine_asof
    stage = (d.get("t1") or {}).get("stage", "normal")
    if stage not in T1_STAGE_TO_TIER:
        raise ValueError(f"unknown T1 stage {stage!r}")
    t3 = {}
    for name, c in ((d.get("t3") or {}).get("cuts") or {}).items():
        review = c.get("review", "pending")
        if review == "rejected":
            continue
        cf = c.get("cut_fraction")
        t3[name] = T3Name(fails=len(c.get("failed_tests") or ()), confirmed=(review == "confirmed"),
                          cut_fraction=float(cf) if cf else None)
    return TriggerStates(asof_date=asof_date, run_date=to_date(run_date), as_of=as_of,
                         t1_tier=T1_STAGE_TO_TIER[stage],
                         t2_active=bool((d.get("t2") or {}).get("active")), t2_mv=t2_mv, t3=t3,
                         t4_active=bool((d.get("t4") or {}).get("active")), t6_step=t6_step,
                         inputs=dict(inputs or {}))


def phase4_run_fields(result: TargetResult) -> dict:
    """Date fields for recommend.contract.RunInput (same names there): run_date = trade date,
    asof_date = data date (omitted if unknown). Phase 4's data_timestamp is a full ISO
    datetime supplied by Phase 1/2; its date part should equal asof_date."""
    out = {"run_date": result.run_date.isoformat()}
    if result.asof_date is not None:
        out["asof_date"] = result.asof_date.isoformat()
    return out


def to_phase4_targets(result: TargetResult, transfer_plan: Optional[dict] = None,
                      cfg: dict | None = None) -> dict:
    """TargetResult -> recommend/contract.py TargetWeights dict.

    base_weights = weights after the T6/BASE step (before T1/T4/T3/T2);
    adjustments  = per-trigger, per-ticker weight deltas from the audit trail, so that
                   base_weights + sum(adjustments) == weights.
    """
    cfg = get_cfg(cfg)
    first = result.steps[0]
    base_w = dict(first.weights_after)
    adjustments, prev = [], base_w
    for st in result.steps[1:]:
        for tk in sorted(set(prev) | set(st.weights_after)):
            delta = st.weights_after.get(tk, 0.0) - prev.get(tk, 0.0)
            if abs(delta) > 1e-12:
                adjustments.append({"trigger": st.trigger, "ticker": tk, "delta": delta, "note": st.description})
        prev = st.weights_after
    step_no = None
    if first.trigger == "T6":
        try:
            step_no = int(first.description.split("glide step ")[1].split(" ")[0])
        except (IndexError, ValueError):
            step_no = None
    notes: dict = {"checks": result.checks, "notes": list(result.notes),
                   "dates": {"asof_date": result.asof_date.isoformat() if result.asof_date else None,
                             "run_date": result.run_date.isoformat(),
                             "glide_keyed_on": "quarter of (asof_date + 1 day) = quarter of run_date"}}
    if result.mv_tilt is not None:
        notes["t2_mv_tilt"] = result.mv_tilt
        if result.mv_tilt.get("status") == "ok":
            notes["t2_mv_tilt_pp"] = round(100 * result.mv_tilt["tilt_capped"], 2)
    transfer = 0.0
    if transfer_plan:
        transfer = float(transfer_plan["transfer"])
        notes["t5_transfer"] = transfer_plan
    return {
        "weights": dict(result.weights),
        "base": "glide" if first.trigger == "T6" else "ips",
        "base_weights": base_w,
        "adjustments": adjustments,
        "glide_step": ({"quarter": step_no, "of": glide_total_steps(cfg)} if step_no is not None else None),
        "transfer_to_section_a": transfer,
        "notes": notes,
    }
