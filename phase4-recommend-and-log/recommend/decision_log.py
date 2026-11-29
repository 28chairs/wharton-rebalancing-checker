"""Append-only decision log (JSONL, hash-chained) with a human approval gate.

Every run appends one ``recommendation`` event. Approval, rejection and
execution are recorded as NEW appended events (``approval`` / ``execution``);
earlier lines are never rewritten. Each line carries ``prev_hash`` and
``entry_hash`` (SHA-256), so any edit to an earlier line is detected and
further appends are refused until it is fixed.

Rules enforced in code:
- ``mark_executed`` is refused unless the latest approval event for that run
  is ``approved`` by a named human (not a system/bot actor).
- Approving a run whose trades include Trigger 3 needs ``t3_confirmed=True``
  (PRD: a person confirms the failure isn't a one-time item).
- A run can't be approved/rejected after it's executed, or executed twice.
"""

from __future__ import annotations

import csv
import fcntl
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .contract import TRIGGER_IDS, RunInput
from .reasons import trigger_summary
from .trades import TradePlan

SCHEMA_VERSION = 1
GENESIS = "0" * 64
SYSTEM_ACTORS = {"", "checker", "system", "auto", "automatic", "bot", "script", "cron",
                 "scheduler", "ai", "agent", "grok", "grok bot", "none", "n/a", "unknown"}

EV_RECOMMENDATION = "recommendation"
EV_APPROVAL = "approval"
EV_EXECUTION = "execution"


class LogIntegrityError(RuntimeError):
    """An existing log line was changed, removed or reordered."""


class ApprovalError(RuntimeError):
    """An approval/execution request breaks the human sign-off rules."""


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _hash(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    return hashlib.sha256(_canon(body).encode("utf-8")).hexdigest()


def _check_human(name: str, role: str) -> str:
    n = (name or "").strip()
    if n.lower() in SYSTEM_ACTORS:
        raise ApprovalError(f"{role} must be a named person, got {name!r}")
    return n


def make_run_id(run: RunInput, plan: TradePlan) -> str:
    digest = hashlib.sha256(_canon({
        "d": run.run_date.isoformat(), "ts": run.data_timestamp,
        "w": run.targets.weights, "h": {k: [p.shares, p.price] for k, p in run.holdings.positions.items()},
        "c": run.holdings.cash, "t": [t.id + t.status for t in run.triggers],
    }).encode()).hexdigest()
    return f"{run.run_date.isoformat()}-{digest[:8]}"


@dataclass
class RunStatus:
    run_id: str
    approval_status: str        # pending | approved | rejected
    approver: str | None
    approved_at: str | None
    approval_note: str
    t3_confirmed: bool
    executed: bool
    executed_by: str | None
    executed_at: str | None


class DecisionLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    # -- low level ----------------------------------------------------------
    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                if line.strip():
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError as e:
                        raise LogIntegrityError(f"line {i} is not valid JSON: {e}") from e
        return out

    def verify(self) -> int:
        """Check the hash chain. Returns the number of entries."""
        prev = GENESIS
        entries = self.entries()
        for i, e in enumerate(entries):
            if e.get("seq") != i:
                raise LogIntegrityError(f"entry {i}: seq {e.get('seq')} out of order (line removed or reordered?)")
            if e.get("prev_hash") != prev:
                raise LogIntegrityError(f"entry {i}: prev_hash mismatch (earlier line changed or removed)")
            if _hash(e) != e.get("entry_hash"):
                raise LogIntegrityError(f"entry {i}: content changed after it was written")
            prev = e["entry_hash"]
        return len(entries)

    def _append(self, event: dict) -> dict:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            entries = self.entries()
            self.verify()
            entry = {"schema": SCHEMA_VERSION, "seq": len(entries),
                     "prev_hash": entries[-1]["entry_hash"] if entries else GENESIS,
                     "recorded_at": _now(), **event}
            entry["entry_hash"] = _hash(entry)
            os.write(fd, (_canon(entry) + "\n").encode("utf-8"))
            os.fsync(fd)
            return entry
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    # -- queries ------------------------------------------------------------
    def recommendation(self, run_id: str) -> dict:
        for e in self.entries():
            if e["event"] == EV_RECOMMENDATION and e["run_id"] == run_id:
                return e
        raise KeyError(f"no run {run_id!r} in {self.path}")

    def run_ids(self) -> list[str]:
        return [e["run_id"] for e in self.entries() if e["event"] == EV_RECOMMENDATION]

    def status(self, run_id: str) -> RunStatus:
        self.recommendation(run_id)
        st = RunStatus(run_id, "pending", None, None, "", False, False, None, None)
        for e in self.entries():
            if e.get("run_id") != run_id:
                continue
            if e["event"] == EV_APPROVAL:
                st.approval_status = e["decision"]
                st.approver, st.approved_at = e["approver"], e["approved_at"]
                st.approval_note, st.t3_confirmed = e.get("note", ""), bool(e.get("t3_confirmed"))
            elif e["event"] == EV_EXECUTION:
                st.executed, st.executed_by, st.executed_at = True, e["executed_by"], e["executed_at"]
        return st

    # -- writes -------------------------------------------------------------
    def record_run(self, run: RunInput, plan: TradePlan, *, report_path: str | None = None,
                   allow_duplicate: bool = False) -> str:
        run_id = make_run_id(run, plan)
        if not allow_duplicate and run_id in self.run_ids():
            raise ValueError(f"run {run_id} is already logged (same date, data and targets)")
        self._append({
            "event": EV_RECOMMENDATION,
            "run_id": run_id,
            "run_date": run.run_date.isoformat(),
            "data_timestamp": run.data_timestamp,
            "run_type": run.run_type,
            "rebalance_reasons": run.rebalance_reasons,
            "section_b_value": round(plan.section_b_value, 2),
            "section_a_value": run.section_a_value,
            "triggers": [{"id": t.id, "name": t.name, "status": t.status, "condition": t.condition,
                          "observed": t.observed, "summary": trigger_summary(t),
                          "detail": t.detail, "skip_reason": t.skip_reason, "active": t.active} for t in run.triggers],
            "triggers_fired": [t.id for t in run.driving],
            "target_weights": run.targets.weights,
            "target_notes": run.targets.notes,
            "transfer_to_section_a": plan.transfer_to_section_a,
            "trades": [t.to_dict() for t in plan.trades],
            "residual_cash": plan.residual_cash,
            "no_trade_reason": plan.no_trade_reason,
            "requires_t3_check": any("T3" in t.drivers for t in plan.trades),
            "report_path": report_path,
            # Snapshot at write time; the live status is derived from later events.
            "approval": {"status": "pending", "approver": None, "approved_at": None},
            "executed": False,
        })
        return run_id

    def approve(self, run_id: str, approver: str, *, decision: str = "approved", note: str = "",
                t3_confirmed: bool = False, approved_at: str | None = None) -> dict:
        if decision not in ("approved", "rejected"):
            raise ApprovalError("decision must be 'approved' or 'rejected'")
        name = _check_human(approver, "approver")
        rec = self.recommendation(run_id)
        st = self.status(run_id)
        if st.executed:
            raise ApprovalError(f"run {run_id} is already executed; approvals are final")
        if decision == "approved" and rec.get("requires_t3_check") and not t3_confirmed:
            raise ApprovalError("this run has Trigger 3 trades: confirm the failures aren't one-time "
                                "items (t3_confirmed / --t3-confirmed) before approving")
        return self._append({"event": EV_APPROVAL, "run_id": run_id, "decision": decision,
                             "approver": name, "approved_at": approved_at or _now(),
                             "note": note, "t3_confirmed": bool(t3_confirmed)})

    def mark_executed(self, run_id: str, executed_by: str, *, note: str = "",
                      executed_at: str | None = None) -> dict:
        name = _check_human(executed_by, "executed_by")
        rec = self.recommendation(run_id)
        st = self.status(run_id)
        if st.approval_status != "approved" or not st.approver:
            raise ApprovalError(f"run {run_id} has no human approval (status: {st.approval_status}); "
                                "nothing is marked executed without sign-off")
        if st.executed:
            raise ApprovalError(f"run {run_id} is already marked executed")
        if not rec.get("trades"):
            raise ApprovalError(f"run {run_id} has no trades to execute")
        return self._append({"event": EV_EXECUTION, "run_id": run_id, "executed_by": name,
                             "executed_at": executed_at or _now(), "approved_by": st.approver,
                             "note": note})

    # -- CSV export -----------------------------------------------------------
    def export_csv(self, out: str | Path, kind: str = "runs") -> Path:
        self.verify()
        rows = {"runs": self._run_rows, "trades": self._trade_rows, "events": self._event_rows}[kind]()
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = list(rows)
        with open(out, "w", newline="", encoding="utf-8") as f:
            if rows:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
        return out

    def _recs(self) -> Iterable[dict]:
        return (e for e in self.entries() if e["event"] == EV_RECOMMENDATION)

    def _run_rows(self) -> Iterable[dict]:
        for r in self._recs():
            st = self.status(r["run_id"])
            row = {"run_id": r["run_id"], "run_date": r["run_date"], "data_timestamp": r["data_timestamp"],
                   "run_type": r["run_type"], "section_b_value": r["section_b_value"],
                   "triggers_fired": " ".join(r["triggers_fired"])}
            trig = {t["id"]: t for t in r["triggers"]}
            for tid in TRIGGER_IDS:
                t = trig.get(tid, {})
                row[f"{tid}_status"] = t.get("status", "")
                row[f"{tid}_values"] = _canon(t.get("observed", {})) if t else ""
                row[f"{tid}_summary"] = t.get("summary", "")
            row.update({
                "n_trades": len(r["trades"]),
                "trades": "; ".join(f"{t['side']} {t['shares']:g} {t['ticker']} ${t['amount']:,.2f}" for t in r["trades"]),
                "reasons": " || ".join(f"{t['ticker']}: {t['reason']}" for t in r["trades"]),
                "transfer_to_section_a": r["transfer_to_section_a"],
                "residual_cash": r["residual_cash"],
                "approval_status": st.approval_status, "approver": st.approver or "",
                "approved_at": st.approved_at or "", "approval_note": st.approval_note,
                "t3_confirmed": st.t3_confirmed, "executed": st.executed,
                "executed_by": st.executed_by or "", "executed_at": st.executed_at or "",
                "recorded_at": r["recorded_at"], "entry_hash": r["entry_hash"],
            })
            yield row

    def _trade_rows(self) -> Iterable[dict]:
        for r in self._recs():
            st = self.status(r["run_id"])
            for t in r["trades"]:
                yield {"run_id": r["run_id"], "run_date": r["run_date"], "ticker": t["ticker"],
                       "side": t["side"], "shares": t["shares"], "price": t["price"], "amount": t["amount"],
                       "from_weight": round(t["from_weight"], 6), "to_weight": round(t["to_weight"], 6),
                       "post_trade_weight": round(t["post_trade_weight"], 6), "reason": t["reason"],
                       "drivers": " ".join(t["drivers"]), "approval_status": st.approval_status,
                       "approver": st.approver or "", "executed": st.executed}

    def _event_rows(self) -> Iterable[dict]:
        for e in self.entries():
            yield {"seq": e["seq"], "event": e["event"], "run_id": e["run_id"],
                   "recorded_at": e["recorded_at"],
                   "actor": e.get("approver") or e.get("executed_by") or "checker",
                   "decision": e.get("decision", ""), "t3_confirmed": e.get("t3_confirmed", ""),
                   "note": e.get("note", ""), "prev_hash": e["prev_hash"], "entry_hash": e["entry_hash"]}
