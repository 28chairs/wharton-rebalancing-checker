"""Input contract for Phase 4.

Phase 4 consumes ONE object per run (``RunInput``), either built in Python or
loaded from JSON (see README "Input contract" and ``tests/fixtures/*.json``):

- holdings:  Section B positions (shares + price from the run's data snapshot) and cash
- triggers:  one ``TriggerResult`` per trigger T1..T6 from Phase 2
- targets:   final target weights from Phase 3, plus the per-trigger adjustments
             that produced them (used for the plain-English reasons)

Weights are FRACTIONS of Section B (0.35 == 35%). Percent-style observed values
(drawdowns, shortfalls) are in percent units and are only displayed, never used
for maths.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Mapping

# --- Section B universe (PRD Section 2) ------------------------------------
CORE = ("SPMO", "QUAL", "SGOV")
AI_IT_SLICE = ("MSFT", "AVGO", "TSM", "ANET")
LAURA_SLICE = ("ADBE", "NWSA", "ADSK", "SHOP", "FIG", "SCHL", "DUOL")
GROWTH_SLEEVE = AI_IT_SLICE + LAURA_SLICE
UNIVERSE = CORE + GROWTH_SLEEVE

IPS_TARGETS: dict[str, float] = {
    "SPMO": 0.35, "QUAL": 0.40, "SGOV": 0.05,
    "MSFT": 0.03, "AVGO": 0.025, "TSM": 0.025, "ANET": 0.02,
    "ADBE": 0.025, "NWSA": 0.015, "ADSK": 0.015, "SHOP": 0.015,
    "FIG": 0.01, "SCHL": 0.01, "DUOL": 0.01,
}

SLEEVE_NAME_CAP = 0.03          # PRD Section 8: no sleeve name above 3% of Section B
WEIGHT_SUM_TOLERANCE = 1e-4     # Phase 3 may round weights
TRANSFER_EARLIEST = date(2033, 1, 1)  # PRD 4/T5 + Section 8: no withdrawals before Jan 2033

TRIGGER_IDS = ("T1", "T2", "T3", "T4", "T5", "T6")
# PRD Section 5 priority order (highest first)
TRIGGER_PRIORITY = ("T5", "T6", "T1", "T4", "T2", "T3")

TRIGGER_NAMES = {
    "T1": "Market correction",
    "T2": "Momentum underperformance",
    "T3": "Fundamental deterioration",
    "T4": "Tech valuation expansion",
    "T5": "Section A funding shortfall",
    "T6": "Glide path",
}
# Default "condition checked" text, used when Phase 2 doesn't send one.
DEFAULT_CONDITIONS = {
    "T1": "S&P 500 month-end close >= 10% below 52-week high (>= 15% escalates); redeploy above 10-month MA",
    "T2": "SPMO trails S&P 500 3 consecutive months with total shortfall >= 1.5%",
    "T3": ">= 2 of 3 fail per sleeve name: EPS -10%, ROE -3 pts, Debt/EBITDA +0.5x (needs human one-time-item check)",
    "T4": "Tech rel. P/B z-score > 2 AND rel. multiple up > 25% in 12 months; restore when z < 0.5",
    "T5": "January: Section A < 95% of 7% path AND 5% projection < $458,112; transfer only Jan 2033",
    "T6": "From Q4 2030, linear quarterly glide to 10/50/5/35 by Jan 2033",
}

# Same status vocabulary as Phase 2 (trigger_engine/rules.py).
STATUS_FIRED = "fired"                # newly triggered (or escalated) this run
STATUS_ACTIVE = "active"              # still in effect from an earlier run (T1 defensive, T2 hold, T4 trim, T6)
STATUS_RELEASED = "released"          # ended this run (T1 redeploy, T2 hold over, T4 restore): causes trades
STATUS_NOT_FIRED = "not_fired"        # evaluated, condition not met
STATUS_WATCH = "watch"                # T5 watch flag (no trade)
STATUS_PENDING_REVIEW = "pending_review"  # T3 fired but waiting for the human one-time-item check
STATUS_SKIPPED = "skipped"            # input missing/stale: PRD Section 6 says skip + log reason, never guess
STATUS_NOT_SCHEDULED = "not_scheduled"  # not this trigger's turn on the calendar
STATUSES = (STATUS_FIRED, STATUS_ACTIVE, STATUS_RELEASED, STATUS_NOT_FIRED, STATUS_WATCH,
            STATUS_PENDING_REVIEW, STATUS_SKIPPED, STATUS_NOT_SCHEDULED)
# statuses listed in the "not fired" summary
NOT_FIRED_STATUSES = (STATUS_NOT_FIRED, STATUS_WATCH, STATUS_NOT_SCHEDULED, STATUS_PENDING_REVIEW, STATUS_SKIPPED)
# statuses that mean "something changed this run", so trades are due even off-quarter
STATE_CHANGE_STATUSES = (STATUS_FIRED, STATUS_RELEASED)

RUN_TYPES = ("quarterly", "monthly", "event")


class ContractError(ValueError):
    """The input doesn't satisfy the Phase 4 contract or a PRD guardrail."""


def _get(obj: Any, key: str, default: Any = None) -> Any:
    """Read a field from a dict or an object (so Phase 2/3 dataclasses plug in)."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


@dataclass(frozen=True)
class Position:
    ticker: str
    shares: float
    price: float

    @property
    def value(self) -> float:
        return self.shares * self.price


@dataclass
class Holdings:
    positions: dict[str, Position]
    cash: float = 0.0

    @property
    def market_value(self) -> float:
        return sum(p.value for p in self.positions.values()) + self.cash

    def shares(self, ticker: str) -> float:
        p = self.positions.get(ticker)
        return p.shares if p else 0.0

    def price(self, ticker: str) -> float | None:
        p = self.positions.get(ticker)
        return p.price if p else None

    @classmethod
    def from_dict(cls, d: Any) -> "Holdings":
        raw = _get(d, "positions", {}) or {}
        positions: dict[str, Position] = {}
        items = raw.items() if isinstance(raw, Mapping) else ((_get(p, "ticker"), p) for p in raw)
        for ticker, p in items:
            positions[ticker] = Position(ticker, float(_get(p, "shares", 0.0)), float(_get(p, "price")))
        return cls(positions=positions, cash=float(_get(d, "cash", 0.0) or 0.0))


@dataclass
class TriggerResult:
    """One trigger's outcome. Accepts Phase 2's ``TriggerResult.to_dict()`` as-is:
    ``{"trigger", "status", "active", "state_changed", "reason", "values"}``."""
    id: str
    status: str
    name: str = ""
    condition: str = ""
    observed: dict[str, Any] = field(default_factory=dict)   # Phase 2 "values"
    detail: str = ""           # Phase 2 "reason": full factual sentence
    summary: str = ""          # optional short text; otherwise built from observed values
    skip_reason: str = ""
    active: bool | None = None  # Phase 2 "active": adjusts targets after this run
    state_changed: bool | None = None

    @property
    def is_driving(self) -> bool:
        """True if this trigger shapes the targets this run."""
        if self.active is not None:
            return bool(self.active)
        return self.status in (STATUS_FIRED, STATUS_ACTIVE)

    @classmethod
    def from_dict(cls, d: Any) -> "TriggerResult":
        tid = str(_get(d, "id") or _get(d, "trigger") or "").upper()
        status = str(_get(d, "status") or "").lower()
        detail = _get(d, "reason", "") or _get(d, "detail", "") or ""
        skip = _get(d, "skip_reason", "") or ""
        if status == STATUS_SKIPPED and not skip and detail:
            skip = detail.split("skipped: ", 1)[-1]
        active = _get(d, "active")
        return cls(
            id=tid,
            status=status,
            name=_get(d, "name", "") or TRIGGER_NAMES.get(tid, ""),
            condition=_get(d, "condition", "") or DEFAULT_CONDITIONS.get(tid, ""),
            observed=dict(_get(d, "values", None) or _get(d, "observed", None) or {}),
            detail=detail,
            summary=_get(d, "summary", "") or "",
            skip_reason=skip,
            active=None if active is None else bool(active),
            state_changed=_get(d, "state_changed"),
        )


@dataclass(frozen=True)
class Adjustment:
    """One trigger's change to one ticker's weight, as computed by Phase 3."""
    trigger: str
    ticker: str
    delta: float               # weight fraction, + adds weight, - removes
    note: str = ""

    @classmethod
    def from_dict(cls, d: Any) -> "Adjustment":
        return cls(str(_get(d, "trigger")).upper(), str(_get(d, "ticker")),
                   float(_get(d, "delta")), _get(d, "note", "") or "")


@dataclass
class TargetWeights:
    weights: dict[str, float]
    base: str = "ips"                          # "ips" or "glide"
    base_weights: dict[str, float] | None = None   # targets before T1/T4/T2/T3 adjustments
    adjustments: list[Adjustment] = field(default_factory=list)
    glide_step: dict[str, Any] | None = None   # {"quarter": 2, "of": 9}
    transfer_to_section_a: float = 0.0         # T5, January 2033 only (dollars)
    notes: dict[str, Any] = field(default_factory=dict)  # e.g. T2 mean-variance tilt

    @classmethod
    def from_dict(cls, d: Any) -> "TargetWeights":
        base_w = _get(d, "base_weights")
        return cls(
            weights={k: float(v) for k, v in (_get(d, "weights") or {}).items()},
            base=_get(d, "base", "ips") or "ips",
            base_weights={k: float(v) for k, v in base_w.items()} if base_w else None,
            adjustments=[Adjustment.from_dict(a) for a in (_get(d, "adjustments") or [])],
            glide_step=_get(d, "glide_step"),
            transfer_to_section_a=float(_get(d, "transfer_to_section_a", 0.0) or 0.0),
            notes=dict(_get(d, "notes", {}) or {}),
        )


@dataclass
class RunInput:
    run_date: date
    data_timestamp: str
    holdings: Holdings
    triggers: list[TriggerResult]
    targets: TargetWeights
    run_type: str = "quarterly"
    section_a_value: float | None = None
    rebalance_due: bool | None = None     # Phase 2 EngineResult.rebalance_due, if available
    rebalance_reasons: list[str] = field(default_factory=list)

    # -- convenience -------------------------------------------------------
    def trigger(self, tid: str) -> TriggerResult:
        for t in self.triggers:
            if t.id == tid:
                return t
        raise KeyError(tid)

    @property
    def driving(self) -> list[TriggerResult]:
        order = {t: i for i, t in enumerate(TRIGGER_PRIORITY)}
        return sorted((t for t in self.triggers if t.is_driving), key=lambda t: order[t.id])

    @property
    def released(self) -> list[TriggerResult]:
        return [t for t in self.triggers if t.status == STATUS_RELEASED]

    def trades_due(self) -> bool:
        """PRD 3 "no signal, no trade": trade at the quarterly rebalance, or when a
        trigger changes state (optimized-triggers.md conflict rule 5)."""
        if self.rebalance_due is not None:
            return bool(self.rebalance_due)
        return self.run_type in ("quarterly", "event") or any(
            t.status in STATE_CHANGE_STATUSES for t in self.triggers)

    @classmethod
    def from_dict(cls, d: Any) -> "RunInput":
        rd = _get(d, "run_date")
        run = cls(
            run_date=rd if isinstance(rd, date) else date.fromisoformat(str(rd)),
            data_timestamp=str(_get(d, "data_timestamp") or ""),
            holdings=Holdings.from_dict(_get(d, "holdings") or {}),
            triggers=[TriggerResult.from_dict(t) for t in (_get(d, "triggers") or [])],
            targets=TargetWeights.from_dict(_get(d, "targets") or {}),
            run_type=str(_get(d, "run_type", "quarterly") or "quarterly"),
            section_a_value=_get(d, "section_a_value"),
            rebalance_due=_get(d, "rebalance_due"),
            rebalance_reasons=list(_get(d, "rebalance_reasons") or []),
        )
        run.normalize()
        run.validate()
        return run

    # -- normalization + validation ---------------------------------------
    def normalize(self) -> None:
        """Fill in a 'skipped' result for any trigger Phase 2 didn't report (never guess)."""
        seen = {t.id for t in self.triggers}
        for tid in TRIGGER_IDS:
            if tid not in seen:
                self.triggers.append(TriggerResult(
                    id=tid, status=STATUS_SKIPPED, name=TRIGGER_NAMES[tid],
                    condition=DEFAULT_CONDITIONS[tid],
                    skip_reason="no result from trigger engine"))
        order = {t: i for i, t in enumerate(TRIGGER_IDS)}
        self.triggers.sort(key=lambda t: order.get(t.id, 99))

    def validate(self) -> None:
        errs: list[str] = []
        if not self.data_timestamp:
            errs.append("data_timestamp is required (PRD Section 7 log field)")
        if self.run_type not in RUN_TYPES:
            errs.append(f"run_type must be one of {RUN_TYPES}, got {self.run_type!r}")

        ids = [t.id for t in self.triggers]
        for tid in ids:
            if tid not in TRIGGER_IDS:
                errs.append(f"unknown trigger id {tid!r}")
        if len(ids) != len(set(ids)):
            errs.append("duplicate trigger results")
        for t in self.triggers:
            if t.status not in STATUSES:
                errs.append(f"{t.id}: status must be one of {STATUSES}, got {t.status!r}")
            if t.status == STATUS_SKIPPED and not t.skip_reason:
                errs.append(f"{t.id}: skipped triggers need a skip_reason")

        h = self.holdings
        if h.cash < 0:
            errs.append("cash is negative (no leverage allowed)")
        for tk, p in h.positions.items():
            if tk not in UNIVERSE:
                errs.append(f"holding {tk!r} is not a Section B name (no Section A trades)")
            if p.shares < 0:
                errs.append(f"{tk}: negative shares (no shorting)")
            if not (p.price > 0 and math.isfinite(p.price)):
                errs.append(f"{tk}: price must be positive")

        w = self.targets.weights
        if not w:
            errs.append("targets.weights is empty")
        for tk, v in w.items():
            if tk not in UNIVERSE:
                errs.append(f"target {tk!r} is not a Section B name (sleeve list is a team decision)")
            if v < -1e-12 or v > 1 + 1e-12:
                errs.append(f"{tk}: weight {v} outside 0-100%")
            if tk in GROWTH_SLEEVE and v > SLEEVE_NAME_CAP + 1e-9:
                errs.append(f"{tk}: weight {v:.4f} above the 3% sleeve-name cap")
            if v > 0 and h.price(tk) is None:
                errs.append(f"{tk}: target weight but no price in holdings snapshot")
        total = sum(w.values())
        if w and abs(total - 1.0) > WEIGHT_SUM_TOLERANCE:
            errs.append(f"target weights sum to {total:.6f}, not 1.0")

        tr = self.targets.transfer_to_section_a
        if tr < 0:
            errs.append("transfer_to_section_a cannot be negative")
        if tr > 0:
            if self.run_date < TRANSFER_EARLIEST or (self.run_date.year, self.run_date.month) != (2033, 1):
                errs.append("transfer to Section A is only allowed in January 2033 (no withdrawals before 2033)")
            if tr > h.market_value + 1e-6:
                errs.append("transfer exceeds Section B value (must be min(shortfall, B))")
            if not self.trigger("T5").is_driving:
                errs.append("transfer to Section A requires T5 to have fired")

        if errs:
            raise ContractError("; ".join(errs))


def load_run_input(path: str | Path) -> RunInput:
    with open(path, encoding="utf-8") as f:
        return RunInput.from_dict(json.load(f))
