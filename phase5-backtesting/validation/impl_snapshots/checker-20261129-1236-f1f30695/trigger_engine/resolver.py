"""Minimal Section 5 ordering for Phase 2.

Only orders and labels the triggers that are in effect, using the PRD Section 5
priority from config ([resolver].priority). It builds NO weights and applies NO
conflict rules: those belong to Phase 3 (optimize/targets.py build_targets).
"""
from __future__ import annotations

from typing import Dict, List

from .config import Config

LABELS = {
    "T1": "market correction (sets the SGOV level)",
    "T2": "momentum underperformance",
    "T3": "single-stock fundamentals",
    "T4": "tech valuation",
    "T5": "Section A funding (overrides everything in January 2033)",
    "T6": "glide path (sets the base targets)",
}


def order_fired(signals: Dict[str, "TriggerResult"], cfg: Config) -> List[dict]:  # noqa: F821
    """Return the active triggers in PRD Section 5 priority order, each labelled."""
    out = []
    for rank, t in enumerate(cfg.resolver.priority, start=1):
        r = signals.get(t)
        if r is not None and r.active:
            out.append({"trigger": t, "priority": rank, "label": LABELS[t], "status": r.status})
    return out
