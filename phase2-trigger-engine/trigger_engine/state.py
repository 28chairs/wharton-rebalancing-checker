"""Serializable engine state carried between runs (JSON round-trip)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict, replace
from typing import Dict, Optional

STATE_VERSION = 1

T1_NORMAL = "normal"
T1_DEFENSIVE = "defensive"     # SGOV raised to the defensive level (35%)
T1_ESCALATED = "escalated"     # SGOV raised to the escalation level (50%)
T1_STAGES = (T1_NORMAL, T1_DEFENSIVE, T1_ESCALATED)


@dataclass(frozen=True)
class T1State:
    stage: str = T1_NORMAL
    since: Optional[str] = None          # ISO date the current non-normal stage began
    entered: Optional[str] = None        # ISO date the defensive cycle began

    @property
    def active(self) -> bool:
        return self.stage != T1_NORMAL


@dataclass(frozen=True)
class T2State:
    active: bool = False
    start_month: Optional[str] = None    # "YYYY-MM" of the month-end that fired
    end_month: Optional[str] = None      # "YYYY-MM" when the hold ends (start + hold_months)


@dataclass(frozen=True)
class T3Cut:
    fired_on: str                        # ISO date of the fundamentals run that fired
    failed_tests: tuple                  # e.g. ("eps", "roe")
    review: str = "pending"              # pending | confirmed | rejected
    action: str = "halve"                # halve (default, also when all 3 fail) | exit (reviewer choice, all 3 failed only)
    review_log: tuple = ()               # append-only: {"date", "event", "reviewer", "decision", "action", "note", ...}
    rereview: bool = False               # failed tests changed after review; a person should look again
    # Kept only so older state dicts (and optimize/'s test fixture) still load. Phase 2
    # no longer fills it (None): Phase 3 owns cut sizes (optimize.adapters treats None as "use config").
    cut_fraction: Optional[float] = None


@dataclass(frozen=True)
class T3State:
    cuts: Dict[str, T3Cut] = field(default_factory=dict)
    cleared: Dict[str, dict] = field(default_factory=dict)   # name -> last manual clear {cleared_on, reviewer, note, failed_tests, review_log}

    def active_cuts(self, require_confirmation: bool) -> Dict[str, T3Cut]:
        return {n: c for n, c in self.cuts.items()
                if c.review == "confirmed" or (not require_confirmation and c.review != "rejected")}


@dataclass(frozen=True)
class T4State:
    active: bool = False
    since: Optional[str] = None


@dataclass(frozen=True)
class EngineState:
    version: int = STATE_VERSION
    last_as_of: Optional[str] = None     # kept for compatibility; equals asof_date
    asof_date: Optional[str] = None      # data date of the run that produced this state (e.g. 2030-12-31)
    run_date: Optional[str] = None       # date the checker run happens (next trading day, e.g. 2031-01-02)
    t1: T1State = field(default_factory=T1State)
    t2: T2State = field(default_factory=T2State)
    t3: T3State = field(default_factory=T3State)
    t4: T4State = field(default_factory=T4State)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["t3"] = {"cuts": {n: {**asdict(c), "failed_tests": list(c.failed_tests),
                                "review_log": [dict(e) for e in c.review_log]}
                            for n, c in self.t3.cuts.items()},
                   "cleared": {n: dict(v) for n, v in self.t3.cleared.items()}}
        return d

    def to_json(self, **kw) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, **kw)

    @classmethod
    def from_dict(cls, d: dict) -> "EngineState":
        if d.get("version", STATE_VERSION) != STATE_VERSION:
            raise ValueError(f"unsupported state version {d.get('version')}")
        t1 = T1State(**d.get("t1", {}))
        if t1.stage not in T1_STAGES:
            raise ValueError(f"bad T1 stage {t1.stage}")
        cuts = {n: T3Cut(**{**c, "failed_tests": tuple(c["failed_tests"]),
                            "review_log": tuple(dict(e) for e in c.get("review_log", ()))})
                for n, c in d.get("t3", {}).get("cuts", {}).items()}
        cleared = {n: dict(v) for n, v in d.get("t3", {}).get("cleared", {}).items()}
        return cls(version=d.get("version", STATE_VERSION), last_as_of=d.get("last_as_of"),
                   asof_date=d.get("asof_date", d.get("last_as_of")), run_date=d.get("run_date"),
                   t1=t1, t2=T2State(**d.get("t2", {})), t3=T3State(cuts=cuts, cleared=cleared), t4=T4State(**d.get("t4", {})))

    @classmethod
    def from_json(cls, s: str) -> "EngineState":
        return cls.from_dict(json.loads(s))

    def with_(self, **kw) -> "EngineState":
        return replace(self, **kw)
