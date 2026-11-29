"""Input/output schema for Phase 3.

Phase 2 (trigger engine, Nova) is expected to emit one `TriggerStates` per run.
These are the *effective* states after Phase 2's state tracking (T1 defend/redeploy,
T2 six-month hold, T4 trim/restore). If a Phase 2 input was stale, Phase 2 must
carry the prior state forward (PRD §6 "never guesses"); this module applies the
states it is given and never infers them from market data.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import warnings
from datetime import date
from typing import Optional, Sequence

from .dates import resolve_trade_date, to_date


@dataclass
class T3Name:
    """One growth-sleeve name's Trigger 3 result (PRD §4 T3)."""
    fails: int                 # number of the 3 tests failed (0..3)
    confirmed: bool = False    # PRD §4 T3 gate / §8: a person confirmed it is not a one-time item
    cut_fraction: Optional[float] = None  # optional per-name override (Phase 2 T3Cut action "exit" -> 1.0)
    rereview: bool = False     # Phase 2: failed tests changed after review; a person should look again


@dataclass
class MVInputs:
    """Trailing monthly total returns for the T2 mean-variance log (PRD §4 T2)."""
    spmo: Sequence[float]
    qual: Sequence[float]
    spmo_minus_spx_3m: Optional[float] = None  # sum of last 3 monthly x_m (BRN T2), for the optional haircut


@dataclass
class TriggerStates:
    # Dates (see dates.py / README "Date convention"). Give asof_date, run_date, or both.
    asof_date: Optional[date] = None     # data date (month-/quarter-end close), = Phase 2 EngineResult.as_of
    run_date: Optional[date] = None      # next trading day, when trades are recommended (= Phase 4 run_date)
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
    # T6: None -> derive from the dates (calendar rule). Phase 2 may pass an explicit step 0..N (N = glide_total_steps(), 10 by default).
    t6_step: Optional[int] = None
    # T6 explicit glide fraction 0..1 (any glide_mode). None -> derive from the dates.
    t6_fraction: Optional[float] = None
    # Free-form trigger input values from Phase 2, echoed into the log untouched.
    inputs: dict = field(default_factory=dict)
    # DEPRECATED alias with the OLD meaning: the trade date (what run_date means now).
    as_of: Optional[date] = None

    def __post_init__(self):
        if self.as_of is not None:
            warnings.warn("TriggerStates.as_of is deprecated: it means the trade date; pass run_date "
                          "(and asof_date, the data date) instead", DeprecationWarning, stacklevel=3)
            as_of = to_date(self.as_of)
            if self.run_date is not None and to_date(self.run_date) != as_of:
                raise ValueError(f"as_of {as_of} (deprecated alias of run_date) conflicts with run_date {self.run_date}")
            self.run_date = as_of
            self.as_of = None
        self.asof_date = to_date(self.asof_date)
        self.run_date = to_date(self.run_date)
        resolve_trade_date(self.asof_date, self.run_date)  # validates now, not later

    @property
    def trade_date(self) -> date:
        """run_date, or the next trading day after asof_date when run_date is absent. Drives T6 and the T5 gate."""
        return resolve_trade_date(self.asof_date, self.run_date)

    @classmethod
    def from_dict(cls, d: dict) -> "TriggerStates":
        d = dict(d)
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
    asof_date: Optional[date]  # data date (None if only a run_date was given)
    run_date: date             # trade date used for T6 (run_date, or next trading day after asof_date)
    weights: dict              # name-level: SPMO, QUAL, SGOV + 11 sleeve names; sums to 1
    sleeves: dict              # SPMO, QUAL, GROWTH, SGOV
    steps: list
    mv_tilt: Optional[dict]
    checks: dict               # {"ok": bool, "violations": [...]}
    notes: list
    glide: Optional[dict] = None  # {mode, fraction, quarter, of, evaluated_month, m}

    def to_dict(self) -> dict:
        out = asdict(self)
        out["asof_date"] = self.asof_date.isoformat() if self.asof_date else None
        out["run_date"] = self.run_date.isoformat()
        return out

    @property
    def as_of(self) -> date:
        """DEPRECATED: the trade date (old meaning). Use run_date."""
        return self.run_date
