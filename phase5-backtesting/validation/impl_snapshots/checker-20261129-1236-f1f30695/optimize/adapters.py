"""Adapters to the neighbouring phases. Duck-typed: nothing from trigger_engine/ or
recommend/ is imported, so this module works while those phases are still changing.

  Phase 2 -> Phase 3:  states_from_engine(EngineResult | EngineState | dict)  (dates read from Phase 2)
  Phase 3 -> Phase 4:  to_phase4_targets(TargetResult, transfer_plan=None)
                       -> dict accepted by recommend.contract.TargetWeights.from_dict
                       phase4_run_fields(TargetResult) -> {"run_date": ...} for RunInput
"""
from __future__ import annotations

import warnings
from datetime import date
from typing import Any, Optional

from .config import get_cfg
from .dates import to_date
from .schema import MVInputs, T3Name, TargetResult, TriggerStates

# trigger_engine/state.py T1 stages -> tier
T1_STAGE_TO_TIER = {"normal": 0, "defensive": 1, "escalated": 2}


def _d(obj: Any) -> dict:
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return dict(obj)


def _pick(name: str, from_engine: Optional[date], given: Optional[date], source: str) -> Optional[date]:
    if from_engine is not None and given is not None and from_engine != given:
        raise ValueError(f"{name} {given} ({source}) != Phase 2 {name} {from_engine}")
    return from_engine if from_engine is not None else given


def states_from_engine(engine: Any, as_of: Optional[date] = None, *, asof_date: Optional[date] = None,
                       run_date: Optional[date] = None, t2_mv: Optional[MVInputs] = None,
                       t6_step: Optional[int] = None, inputs: Optional[dict] = None,
                       t6_fraction: Optional[float] = None) -> TriggerStates:
    """Build TriggerStates from Phase 2 output. The dates come from Phase 2 itself:

      EngineState (or its dict):            asof_date (else last_as_of), run_date
      EngineResult (or its to_dict()):      state.asof_date / asof_date / as_of, state.run_date / run_date

    Keyword asof_date / run_date are fallbacks for older states that lack them; if both
    Phase 2 and the caller give a date they must agree (ValueError otherwise).
    `as_of` (2nd positional) is DEPRECATED: it means the DATA date (Phase 2's as_of) and is
    used only as a fallback for asof_date. If run_date is still unknown, TriggerStates uses
    the next trading day after asof_date as the trade date.

    T3 cuts: review "confirmed" -> applied; "pending" -> reported, not applied;
    "rejected" -> ignored. fails = len(failed_tests). action "halve" -> config cut
    (t3_cut_fraction / t3_cut_fraction_all_three); "exit" -> 1.0. rereview -> noted.
    """
    d = _d(engine)
    if "state" in d and isinstance(d["state"], dict):
        top, d = d, d["state"]
    else:
        top = {}
    eng_asof = to_date(d.get("asof_date") or top.get("asof_date") or top.get("as_of") or d.get("last_as_of"))
    eng_run = to_date(d.get("run_date") or top.get("run_date"))
    if as_of is not None:
        warnings.warn("states_from_engine(state, as_of) is deprecated: the dates are read from the "
                      "EngineState (asof_date, run_date)", DeprecationWarning, stacklevel=2)
        if asof_date is not None and to_date(asof_date) != to_date(as_of):
            raise ValueError(f"as_of {as_of} (deprecated) conflicts with asof_date {asof_date}")
        asof_date = asof_date or as_of
    asof_date = _pick("asof_date", eng_asof, to_date(asof_date), "argument")
    run_date = _pick("run_date", eng_run, to_date(run_date), "argument")
    stage = (d.get("t1") or {}).get("stage", "normal")
    if stage not in T1_STAGE_TO_TIER:
        raise ValueError(f"unknown T1 stage {stage!r}")
    t3 = {}
    for name, c in ((d.get("t3") or {}).get("cuts") or {}).items():
        review = c.get("review", "pending")
        if review == "rejected":
            continue
        action = c.get("action")
        cf = c.get("cut_fraction")          # legacy field; Phase 2 no longer fills it
        if action in (None, "halve"):
            frac = float(cf) if cf else None  # None -> config t3_cut_fraction (Phase 3 owns sizes)
        elif action == "exit":
            nf = len(c.get("failed_tests") or ())
            if nf < 3:
                raise ValueError(f"T3 {name}: action 'exit' needs all 3 tests failed, got {nf}")
            frac = 1.0                         # reviewer's choice: name -> 0, proceeds to QUAL
        else:
            raise ValueError(f"unknown T3 action {action!r} for {name}")
        t3[name] = T3Name(fails=len(c.get("failed_tests") or ()), confirmed=(review == "confirmed"),
                          cut_fraction=frac, rereview=bool(c.get("rereview")))
    return TriggerStates(asof_date=asof_date, run_date=run_date,
                         t1_tier=T1_STAGE_TO_TIER[stage],
                         t2_active=bool((d.get("t2") or {}).get("active")), t2_mv=t2_mv, t3=t3,
                         t4_active=bool((d.get("t4") or {}).get("active")), t6_step=t6_step, t6_fraction=t6_fraction,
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
    g = result.glide or {}
    glide_step = None
    if first.trigger == "T6" and g:
        # "quarter"/"of" keep Phase 4's calendar label (2031-01-02 -> quarter 2 of 10 in every mode);
        # "fraction" is the share of the base -> 10/50/5/35 move actually applied.
        glide_step = {"quarter": g["quarter"], "of": g["of"], "fraction": g["fraction"], "mode": g["mode"]}
        if g.get("m") is not None:
            glide_step.update(research_month=g["m"], evaluated_month=g["evaluated_month"])
    notes: dict = {"checks": result.checks, "notes": list(result.notes),
                   "dates": {"asof_date": result.asof_date.isoformat() if result.asof_date else None,
                             "run_date": result.run_date.isoformat(),
                             "glide_keyed_on": ("label: quarter of run_date (= next trading day after asof_date); "
                                                "research_monthly fraction: latest quarter-end month <= asof_date")}}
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
        "glide_step": glide_step,
        "transfer_to_section_a": transfer,
        "notes": notes,
    }
