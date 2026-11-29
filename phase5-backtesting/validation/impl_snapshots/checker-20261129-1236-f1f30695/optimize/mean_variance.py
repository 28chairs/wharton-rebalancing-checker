"""Trigger 2 two-asset (SPMO/QUAL) mean-variance tilt. LOG ONLY.

PRD §4 T2: "the checker also computes a two-asset (SPMO/QUAL) mean-variance tilt
from trailing returns and logs it next to the fixed shift. The fixed 10-point shift
is the default ... The optimizer's suggestion is capped at that same 10 points."

Closed form from rebalancing-checker-brainstorm.md (Trigger 2, "Sample optimization"):
    w_M* = [ (mu_M - mu_Q)/lambda + c (sigma_Q^2 - sigma_MQ) ] / (sigma_M^2 + sigma_Q^2 - 2 sigma_MQ)
with c = w_SPMO + w_QUAL held fixed, w_M* clipped to [0, c], and the optional
momentum haircut mu_M' = mu_M - k |sum x|.
"""
from __future__ import annotations

from .config import get_cfg


def _mean(x):
    return sum(x) / len(x)


def _cov(x, y):
    mx, my = _mean(x), _mean(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (len(x) - 1)


def mv_tilt(spmo_rets, qual_rets, w_spmo: float, w_qual: float,
            spmo_minus_spx_3m: float | None = None, cfg: dict | None = None) -> dict:
    """Return the logged MV suggestion. Inputs are trailing MONTHLY total returns.

    Output keys: status ("ok" | "skipped"), reason, w_spmo_star, tilt_raw (points
    SPMO->QUAL, positive = move to QUAL), tilt_capped (clipped to [0, cap]), plus the
    annualized inputs used.
    """
    cfg = get_cfg(cfg)
    lam = cfg["t2_mv_risk_aversion"]
    k = cfg["t2_mv_momentum_haircut_k"]
    cap = cfg["t2_mv_cap"]
    m, q = list(spmo_rets or []), list(qual_rets or [])
    if len(m) != len(q):
        return {"status": "skipped", "reason": f"length mismatch ({len(m)} vs {len(q)})"}
    if len(m) < cfg["t2_mv_min_obs"]:
        return {"status": "skipped", "reason": f"only {len(m)} monthly obs (< {cfg['t2_mv_min_obs']})"}
    if any(v is None for v in m + q):
        return {"status": "skipped", "reason": "missing return values"}
    mu_m, mu_q = 12 * _mean(m), 12 * _mean(q)
    s_mm, s_qq, s_mq = 12 * _cov(m, m), 12 * _cov(q, q), 12 * _cov(m, q)
    haircut = k * abs(spmo_minus_spx_3m) if (k and spmo_minus_spx_3m is not None) else 0.0
    mu_m_adj = mu_m - haircut
    c = w_spmo + w_qual
    denom = s_mm + s_qq - 2 * s_mq
    if denom <= 1e-12:
        return {"status": "skipped", "reason": "SPMO-QUAL spread variance ~0 (degenerate)"}
    w_star_raw = ((mu_m_adj - mu_q) / lam + c * (s_qq - s_mq)) / denom
    w_star = min(max(w_star_raw, 0.0), c)
    tilt_raw = w_spmo - w_star
    tilt_capped = min(max(tilt_raw, 0.0), cap)
    return {
        "status": "ok", "reason": "",
        "n_obs": len(m), "mu_spmo": mu_m, "mu_spmo_adj": mu_m_adj, "mu_qual": mu_q,
        "var_spmo": s_mm, "var_qual": s_qq, "cov": s_mq, "lambda": lam, "c": c,
        "w_spmo_star_unclipped": w_star_raw, "w_spmo_star": w_star,
        "tilt_raw": tilt_raw, "tilt_capped": tilt_capped, "fixed_shift": cfg["t2_shift"],
        "applied": False,  # PRD: the fixed shift is the default; the tilt is logged only
    }
