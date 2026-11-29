"""Input/output schema for Phase 3.

Phase 2 (trigger engine, Nova) is expected to emit one `TriggerStates` per run.
These are the *effective* states after Phase 2's state tracking (T1 defend/redeploy,
T2 six-month hold, T4 trim/restore). If a Phase 2 input was stale, Phase 2 must
carry the prior state forward (PRD §6 "never guesses"); this module applies the
states it is given and never infers them from market data.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date
from typing import Optional, Sequence


@dataclass
class T3Name:
    """One growth-sleeve name's Trigger 3 result (PRD §4 T3)."""
    fails: int                 # number of the 3 tests failed (0..3)
    confirmed: bool = False    # PRD §4 T3 gate / §8: a person confirmed it is not a one-time item
    cut_fraction: Optional[float] = None  # optional per-name override (Phase 2 T3Cut.cut_fraction)


@dataclass
class MVInputs:
    """Trailing monthly total returns for the T2 mean-variance log (PRD §4 T2)."""
    spmo: Sequence[float]
    qual: Sequence[float]
    spmo_minus_spx_3m: Optional[float] = None  # sum of last 3 monthly x_m (BRN T2), for the optional haircut


@dataclass
class TriggerStates:
    as_of: date
    # T1: 0 = not defensive / redeployed, 1 = tier 1 (DD>=10%), 2 = tier 2 (DD>=15%).
    # Phase 2 keeps the highest tier reached until the 10-month-MA redeploy (BT engine.py t1_maxdd).
    t1_tier: int = 0
    # T2: True while inside the fixed 6-month hold.
    t2_active: bool = False
    t2_mv: Optional[MVInputs] = None
    # T3: per sleeve name. Only names with fails >= 2 AND confirmed=True are cut.
    t3: dict = field(default_factory=dict)      # name -> T3Name
    # T4: True while trimmed (fired z>2 & +25%; held until z<0.5).
    t4_active: bool = False
    # T6: None -> derive from as_of (calendar rule). Phase 2 may pass an explicit step 0..N (N = glide_total_steps(), 10 by default).
    t6_step: Optional[int] = None
    # Free-form trigger input values from Phase 2, echoed into the log untouched.
    inputs: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "TriggerStates":
        d = dict(d)
        as_of = d["as_of"]
        if isinstance(as_of, str):
            as_of = date.fromisoformat(as_of)
        d["as_of"] = as_of
        d["t3"] = {k: (v if isinstance(v, T3Name) else T3Name(**v)) for k, v in (d.get("t3") or {}).items()}
        if d.get("t2_mv") is not None and not isinstance(d["t2_mv"], MVInputs):
            d["t2_mv"] = MVInputs(**d["t2_mv"])
        known = {f for f in cls.__dataclass_fields__}
        unknown = set(d) - known
        if unknown:
            raise ValueError(f"unknown TriggerStates fields: {sorted(unknown)}")
        return cls(**d)


@dataclass
class Step:
    trigger: str               # "BASE", "T6", "T4", "T3", "T2", "T1"
    description: str
    weights_after: dict


@dataclass
class TargetResult:
    as_of: date
    weights: dict              # name-level: SPMO, QUAL, SGOV + 11 sleeve names; sums to 1
    sleeves: dict              # SPMO, QUAL, GROWTH, SGOV
    steps: list
    mv_tilt: Optional[dict]
    checks: dict               # {"ok": bool, "violations": [...]}
    notes: list

    def to_dict(self) -> dict:
        out = asdict(self)
        out["as_of"] = self.as_of.isoformat()
        return out
