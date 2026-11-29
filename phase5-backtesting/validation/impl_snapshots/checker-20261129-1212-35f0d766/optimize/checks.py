"""Weight checks (PRD §8 guardrails, PRD §11 Phase 3 "Weight checks")."""
from __future__ import annotations

from .config import SLEEVE_NAMES, get_cfg


def check_weights(weights: dict, cfg: dict | None = None) -> dict:
    """Validate a name-level weight dict. Never modifies it.

    Rules: sum to 100% (no leverage, no cash outside SGOV), each weight in [0, 1]
    (no shorting/leverage), each sleeve name <= 3% of Section B.
    """
    cfg = get_cfg(cfg)
    tol = cfg["tolerance"]
    cap = cfg["name_cap"]
    v = []
    total = sum(weights.values())
    if abs(total - 1.0) > tol:
        v.append({"rule": "sum_to_100", "detail": f"weights sum to {total:.10f}"})
    for k, w in weights.items():
        if w < -tol:
            v.append({"rule": "no_negative", "name": k, "detail": f"{k} = {w:.6f}"})
        if w > 1.0 + tol:
            v.append({"rule": "no_leverage", "name": k, "detail": f"{k} = {w:.6f} > 100%"})
        if k in SLEEVE_NAMES and w > cap + tol:
            v.append({"rule": "name_cap", "name": k, "detail": f"{k} = {w:.4%} > {cap:.0%} cap"})
    return {"ok": not v, "violations": v}
