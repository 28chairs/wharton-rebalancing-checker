"""Trigger 5: Section A reserve projection and the one-time January 2033 transfer.

PRD §4 T5, §8 guardrails; optimized-triggers.md §1 (T5 row); brainstorm Trigger 5.
Section A is only READ. The transfer is a one-way cash movement between two separate
books (B' = B - T, A' = A + T); nothing here trades inside Section A.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from .config import get_cfg
from .dates import resolve_trade_date, to_date


def reserve_required(cfg: dict | None = None) -> float:
    """PV of ten $50,000 start-of-year payments at the reserve yield (annuity due).
    At 2% this is 458,111.84, which the PRD rounds to $458,112."""
    cfg = get_cfg(cfg)
    y = cfg["t5_reserve_yield"]
    return sum(cfg["t5_payment"] / (1 + y) ** k for k in range(cfg["t5_payments"]))


def path_value(year: int, cfg: dict | None = None) -> float:
    """L_t = 300,000 * 1.07^(t - 2027): Section A's on-track value at the start of `year`."""
    cfg = get_cfg(cfg)
    return cfg["t5_path_start_value"] * (1 + cfg["t5_path_growth"]) ** (year - cfg["t5_path_start_year"])


def project_reserve(a_value: float, year: int, cfg: dict | None = None) -> dict:
    """January watch check (2029-2032). Reports the projected gap; NO earmark (PRD §4 T5).
    `year` = the year of the January trade date (run_date); `a_value` = Section A at the
    data date, normally Dec 31 of the prior year (= A at the start of `year`)."""
    cfg = get_cfg(cfg)
    if a_value is None or a_value < 0:
        raise ValueError("Section A value must be a non-negative number")
    R = cfg["t5_reserve"]
    L = path_value(year, cfg)
    fr = a_value / L
    yrs = cfg["t5_transfer_year"] - year
    proj = a_value * (1 + cfg["t5_projection_growth"]) ** yrs
    shortfall = max(0.0, R - proj)
    watch = fr < cfg["t5_watch_fr"] and proj < R
    return {"year": year, "A": a_value, "L": L, "FR": fr, "projected_A_2033": proj,
            "reserve": R, "projected_shortfall": shortfall, "watch": watch,
            "in_watch_window": year in cfg["t5_watch_years"], "earmark": 0.0}


def is_transfer_date(run_date: date, cfg: dict | None = None) -> bool:
    """Gate on the TRADE date (run_date): the transfer is a cash movement made in January 2033.
    The matching data date is normally 2032-12-31 (A_2033 = Section A at the start of 2033)."""
    cfg = get_cfg(cfg)
    return run_date.year == cfg["t5_transfer_year"] and run_date.month == cfg["t5_transfer_month"]


def plan_transfer(run_date: Optional[date], a_value: float, b_holdings: dict, b_targets: dict,
                  cfg: dict | None = None, *, asof_date: Optional[date] = None) -> dict:
    """T = min(max(0, R - A_2033), B_2033), funded from Section B's SGOV first, then from the
    most overweight holdings (vs `b_targets` at the post-transfer value B - T), then
    pro-rata across what is left.

    run_date:   trade date (January 2033). May be None if asof_date is given (then the next trading day after asof).
    asof_date:  data date the A and B values are from (normally 2032-12-31). Optional.
    b_holdings: Section B dollars by name (SPMO, QUAL, SGOV, sleeve names).
    b_targets:  Section B target weights after the transfer (normally build_targets(...).weights
                for January 2033, i.e. the 10/50/5/35 end mix).
    """
    cfg = get_cfg(cfg)
    asof_date, run_date = to_date(asof_date), to_date(run_date)
    trade = resolve_trade_date(asof_date, run_date)
    if not is_transfer_date(trade, cfg):
        # PRD §8: no withdrawals before 2033; T5 acts in January 2033 only (gate = trade date).
        raise ValueError(f"T5 transfer only allowed with a trade date in {cfg['t5_transfer_year']}-"
                         f"{cfg['t5_transfer_month']:02d}; got trade date {trade} (asof_date {asof_date})")
    if any(v < 0 for v in b_holdings.values()):
        raise ValueError("negative Section B holding")
    B = sum(b_holdings.values())
    R = cfg["t5_reserve"]
    shortfall = max(0.0, R - a_value)
    T = min(shortfall, B)
    sales = {k: 0.0 for k in b_holdings}
    left = dict(b_holdings)
    rem = T
    order = []
    # 1) SGOV first
    s = min(rem, left.get("SGOV", 0.0))
    if s > 0:
        sales["SGOV"] += s; left["SGOV"] -= s; rem -= s; order.append(("SGOV", s))
    # 2) most overweight vs target at post-transfer value
    if rem > 1e-9:
        vprime = B - T
        over = sorted(((left[k] - b_targets.get(k, 0.0) * vprime, k) for k in left if k != "SGOV"), reverse=True)
        for ex, k in over:
            if rem <= 1e-9 or ex <= 0:
                break
            s = min(rem, ex, left[k])
            sales[k] += s; left[k] -= s; rem -= s; order.append((k, s))
    # 3) pro-rata remainder
    if rem > 1e-9:
        pool = sum(left.values())
        for k in left:
            s = rem * left[k] / pool if pool > 0 else 0.0
            sales[k] += s; order.append((k, s))
        left = {k: b_holdings[k] - sales[k] for k in b_holdings}
        rem = 0.0
    return {"run_date": trade.isoformat(), "asof_date": asof_date.isoformat() if asof_date else None,
            "A_before": a_value, "B_before": B, "reserve": R,
            "shortfall": shortfall, "transfer": T, "sales": sales, "funding_order": order,
            "A_after": a_value + T, "B_after": B - T, "fully_funded": a_value + T >= R - 1e-6,
            "uncovered": max(0.0, shortfall - T)}
