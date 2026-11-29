"""One checker run: evaluate T1-T6 and carry state forward.

Phase 2 emits trigger states only. Target weights, the Section 5 conflict
rules and the T5 funding plan belong to Phase 3 (optimize/), which reads
EngineState through optimize.adapters.states_from_engine.
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .config import Config, load_config
from .inputs import CheckerInputs
from .rules import (FIRED, RELEASED, SKIPPED, TriggerResult, evaluate_t1, evaluate_t2, evaluate_t3,
                    evaluate_t4, evaluate_t5, evaluate_t6, is_quarter_end)
from .resolver import order_fired
from .state import EngineState
from .trading_calendar import next_trading_day

OUTPUT_VERSION = 2
DISCLAIMER = ("Educational research tool for a student competition. Not tax or investment advice. "
              "The checker recommends; a person approves. Section A is read only.")
TRIGGERS = ("T1", "T2", "T3", "T4", "T5", "T6")


@dataclass(frozen=True)
class EngineResult:
    as_of: dt.date                      # = asof_date (data date)
    run_date: dt.date                   # checker run date (next trading day unless given)
    signals: Dict[str, TriggerResult]   # T1..T6
    fired: List[str]                    # triggers in effect after this run, PRD Section 5 priority order
    fired_detail: List[dict]            # same, with priority rank, label and status (resolver.order_fired)
    changed: List[str]                  # triggers whose status is fired or released this run
    state: EngineState                  # persist and pass to the next run (and to Phase 3)
    warnings: List[str] = field(default_factory=list)
    rebalance_due: bool = False         # quarter-end data date, or any trigger fired/released (no weights implied)
    rebalance_reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"output_version": OUTPUT_VERSION, "asof_date": self.as_of.isoformat(),
                "run_date": self.run_date.isoformat(), "as_of": self.as_of.isoformat(), "disclaimer": DISCLAIMER,
                "fired": self.fired, "fired_detail": self.fired_detail, "changed": self.changed,
                "signals": {k: v.to_dict() for k, v in self.signals.items()},
                "rebalance_due": self.rebalance_due, "rebalance_reasons": self.rebalance_reasons,
                "warnings": self.warnings, "state": self.state.to_dict()}

    def to_json(self, **kw) -> str:
        return json.dumps(self.to_dict(), **kw)


def evaluate(inputs: CheckerInputs, state: Optional[EngineState] = None,
             cfg: Optional[Config] = None) -> EngineResult:
    cfg = cfg or load_config()
    state = state or EngineState()
    as_of = inputs.as_of
    run_date = resolve_run_date(inputs)
    warnings: List[str] = []
    if state.last_as_of and dt.date.fromisoformat(state.last_as_of) >= as_of:
        warnings.append(f"as_of {as_of} is not after the state's last run {state.last_as_of}")

    o1 = evaluate_t1(inputs.market, state.t1, cfg, as_of)
    o2 = evaluate_t2(inputs.momentum, state.t2, cfg, as_of)
    if not inputs.month_complete:
        return _incomplete_month(inputs, state, cfg)
    o3 = evaluate_t3(inputs.fundamentals, inputs.t3_reviews, state.t3, cfg, as_of,
                     quarterly=inputs.fundamentals_quarterly)
    o4 = evaluate_t4(inputs.tech, state.t4, cfg, as_of)
    o5 = evaluate_t5(inputs.holdings, cfg, as_of)
    o6 = evaluate_t6(cfg, as_of, run_date)
    signals = {"T1": o1.result, "T2": o2.result, "T3": o3.result,
               "T4": o4.result, "T5": o5.result, "T6": o6.result}
    warnings += [r.reason for r in signals.values() if r.status == SKIPPED]
    new_state = EngineState(last_as_of=as_of.isoformat(), asof_date=as_of.isoformat(),
                            run_date=run_date.isoformat(), t1=o1.state, t2=o2.state, t3=o3.state, t4=o4.state)
    order = cfg.resolver.priority
    detail = order_fired(signals, cfg)
    changed = [t for t in order if signals[t].status in (FIRED, RELEASED)]
    reasons = (["quarter-end rebalance"] if is_quarter_end(as_of, cfg) else []) + \
              [f"{t} {signals[t].status}" for t in changed if t != "T6"]
    return EngineResult(as_of=as_of, run_date=run_date, signals=signals,
                        fired=[d["trigger"] for d in detail], fired_detail=detail,
                        changed=changed, state=new_state, warnings=warnings,
                        rebalance_due=bool(reasons), rebalance_reasons=reasons)


def _incomplete_month(inputs: CheckerInputs, state: EngineState, cfg: Config) -> EngineResult:
    """month_complete=False: no rule fires and no state changes (DATA_FORMATS.md: act only on complete months)."""
    why = f"data month ending {inputs.as_of} is not complete (month_complete=False); no rule evaluated"
    active = {"T1": state.t1.active, "T2": state.t2.active, "T3": bool(state.t3.active_cuts(cfg.t3.require_human_confirmation)),
              "T4": state.t4.active, "T5": False, "T6": False}
    signals = {t: TriggerResult(t, SKIPPED, False, False, f"{t} skipped: {why}.", {"carried_active": active[t]})
               for t in TRIGGERS}
    return EngineResult(as_of=inputs.as_of, run_date=resolve_run_date(inputs), signals=signals, fired=[], fired_detail=[], changed=[],
                        state=state, warnings=[why])


def resolve_run_date(inputs: CheckerInputs) -> dt.date:
    """run_date = the explicit input if given, else the next NYSE trading day after asof_date."""
    if inputs.run_date is not None:
        if inputs.run_date < inputs.as_of:
            raise ValueError(f"run_date {inputs.run_date} is before asof_date {inputs.as_of}")
        return inputs.run_date
    return next_trading_day(inputs.as_of)
