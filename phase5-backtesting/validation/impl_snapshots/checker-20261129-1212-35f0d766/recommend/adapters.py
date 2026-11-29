"""Glue from the neighbouring phases into ``RunInput``. Duck-typed: nothing from
trigger_engine/ (Phase 2), optimize/ (Phase 3) or checker/ (Phase 1) is imported
at module load, so this keeps working while those phases change.

  Phase 2 EngineResult (or .to_dict())  -> triggers, run_type, rebalance_due, data date
  Phase 3 TargetResult / to_phase4_targets() dict -> targets
  Phase 1 snapshot holdings.csv + latest.json prices -> holdings (shares + prices)
"""

from __future__ import annotations

import csv
import json
import warnings
from datetime import date
from pathlib import Path
from typing import Any, Mapping

from .contract import Holdings, Position, RunInput, TargetWeights, UNIVERSE, next_weekday


def _d(obj: Any) -> dict:
    if obj is None:
        return {}
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return dict(obj)


# -- holdings -------------------------------------------------------------------
def holdings_from_values(section_b_dollars: Mapping[str, float], prices: Mapping[str, float],
                         cash: float = 0.0, shares: Mapping[str, float] | None = None) -> dict:
    """Dollar values (Phase 2 HoldingsInputs.section_b) + prices -> contract holdings dict.

    Uses actual share counts when given; otherwise shares = value / price (may be fractional,
    which is fine for *current* holdings; the trade list still rounds to whole shares).
    A CASH key in section_b_dollars is treated as cash.
    """
    pos = {}
    cash = float(cash) + float(section_b_dollars.get("CASH", 0.0) or 0.0)
    for tk, v in section_b_dollars.items():
        if tk == "CASH":
            continue
        if tk not in prices or not prices[tk]:
            raise ValueError(f"no price for {tk}; can't size trades (PRD 6: never guess)")
        n = (shares or {}).get(tk)
        pos[tk] = {"shares": float(n) if n not in (None, "") else float(v) / float(prices[tk]),
                   "price": float(prices[tk])}
    return {"cash": cash, "positions": pos}


def prices_from_phase1_latest(latest_json: str | Path) -> tuple[dict[str, float], str | None]:
    """Phase 1 snapshots/<date>/latest.json -> ({ticker: close}, newest price date)."""
    d = json.loads(Path(latest_json).read_text())
    prices, dates = {}, []
    for tk, p in (d.get("prices") or {}).items():
        if tk in UNIVERSE and p.get("close"):
            prices[tk] = float(p["close"])
            if p.get("date"):
                dates.append(p["date"])
    return prices, (max(dates) if dates else None)


def holdings_from_phase1_snapshot(snapshot_dir: str | Path) -> tuple[dict, float | None, str | None]:
    """Phase 1 snapshot dir -> (holdings dict, Section A total, price date).

    Reads holdings.csv (section B rows; shares and price optional) and latest.json prices.
    """
    snap = Path(snapshot_dir)
    prices, price_date = prices_from_phase1_latest(snap / "latest.json")
    values, shares, cash, a_total = {}, {}, 0.0, None
    with open(snap / "holdings.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sec, tk = row.get("section"), row.get("ticker")
            if sec == "A":
                a_total = float(row["market_value_usd"]) if row.get("market_value_usd") else a_total
                continue
            if sec != "B":
                continue
            if tk == "CASH":
                cash += float(row.get("market_value_usd") or 0)
                continue
            if row.get("price"):
                prices[tk] = float(row["price"])
            if row.get("shares"):
                shares[tk] = float(row["shares"])
            mv = row.get("market_value_usd")
            values[tk] = float(mv) if mv else shares.get(tk, 0.0) * prices.get(tk, 0.0)
    return holdings_from_values(values, prices, cash=cash, shares=shares), a_total, price_date


# -- triggers (Phase 2) -----------------------------------------------------------
def triggers_from_engine(engine_result: Any) -> dict:
    """Phase 2 EngineResult (or its to_dict()) -> the trigger/run fields of RunInput."""
    d = _d(engine_result)
    signals = d.get("signals") or {}
    reasons = list(d.get("rebalance_reasons") or [])
    if any("quarter-end" in r for r in reasons):
        run_type = "quarterly"
    elif d.get("rebalance_due"):
        run_type = "event"
    else:
        run_type = "monthly"
    # Dates: asof_date = data date, run_date = next trading day. Phase 2 currently emits only
    # `as_of` (the data date); `asof_date` / `run_date` are used when present.
    return {
        "asof_date": d.get("asof_date") or d.get("as_of"),
        "run_date": d.get("run_date"),
        "triggers": [_d(v) for v in signals.values()],
        "run_type": run_type,
        "rebalance_due": d.get("rebalance_due"),
        "rebalance_reasons": reasons,
    }


# -- targets (Phase 3, with a Phase 2 fallback) ------------------------------------
def targets_from_phase3(result: Any, transfer_plan: dict | None = None) -> dict:
    """Accepts optimize.adapters.to_phase4_targets() output, or a TargetResult (converted here)."""
    if isinstance(result, Mapping) and "weights" in result and "steps" not in result:
        return dict(result)
    from optimize.adapters import to_phase4_targets  # Phase 3's own converter
    return to_phase4_targets(result, transfer_plan=transfer_plan)


# >>> DEPRECATED Phase 2 weights fallback >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
# TODO(remove): Phase 3 (optimize/) is the ONLY source of target weights (coordinator decision,
# Nov 29 2026). Delete this whole block, its test (test_deprecated_engine_fallback) and the
# README "Deprecated" note once Nova confirms trigger_engine no longer emits target weights.
def targets_from_engine_resolution(engine_result: Any) -> dict:
    """DEPRECATED. Fallback when only Phase 2's resolver ran: final weights, no per-ticker
    adjustments (its steps are group-level), so reasons name the driving triggers instead."""
    warnings.warn("targets_from_engine_resolution is deprecated: Phase 3 is the only source of target "
                  "weights", DeprecationWarning, stacklevel=2)
    d = _d(engine_result)
    tr = d.get("transfer") or {}
    return {"weights": dict(d["target_weights"]), "base": "ips", "base_weights": None, "adjustments": [],
            "transfer_to_section_a": float(tr.get("amount") or tr.get("transfer") or 0.0),
            "notes": {"source": "DEPRECATED Phase 2 resolver fallback (no Phase 3 per-ticker audit trail)"}}
# <<< DEPRECATED Phase 2 weights fallback <<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<


def build_run_input(engine_result: Any, holdings: Mapping, targets: Mapping | Any, *,
                    data_timestamp: str, section_a_value: float | None = None,
                    run_date: date | str | None = None, asof_date: date | str | None = None,
                    run_type: str | None = None, cfg: Any = None) -> RunInput:
    """Assemble and validate a RunInput from Phase 1/2/3 outputs.

    If no run_date is given or emitted upstream, it's set to the next weekday after asof_date
    and a warning is recorded (no exchange-holiday calendar)."""
    t = triggers_from_engine(engine_result)
    if asof_date is not None:
        t["asof_date"] = asof_date
    if run_date is not None:
        t["run_date"] = run_date
    inferred_run = False
    if not t.get("run_date"):
        a = t["asof_date"] if isinstance(t["asof_date"], date) else date.fromisoformat(str(t["asof_date"]))
        t["run_date"], inferred_run = next_weekday(a), True
    if run_type is None:
        t.pop("run_type", None)  # let the contract derive it from asof_date (quarter-end or not)
        if not any("quarter-end" in r for r in t.get("rebalance_reasons", [])) and t.get("rebalance_due") is False:
            t["run_type"] = "monthly"
    if run_type is not None:
        t["run_type"] = run_type
    tg = targets if isinstance(targets, TargetWeights) else targets_from_phase3(targets)
    d = {**t, "data_timestamp": data_timestamp, "holdings": holdings,
         "targets": tg, "section_a_value": section_a_value}
    if isinstance(holdings, Holdings):
        d["holdings"] = {"cash": holdings.cash,
                         "positions": {k: {"shares": p.shares, "price": p.price} for k, p in holdings.positions.items()}}
    run = RunInput.from_dict(d, cfg)
    if inferred_run:
        run.warnings.append(f"run_date not provided upstream; set to {run.run_date}, the next weekday "
                            f"after asof_date {run.asof_date}")
    return run


__all__ = ["holdings_from_values", "prices_from_phase1_latest", "holdings_from_phase1_snapshot",
           "triggers_from_engine", "targets_from_phase3", "targets_from_engine_resolution", "build_run_input",
           "Position"]
