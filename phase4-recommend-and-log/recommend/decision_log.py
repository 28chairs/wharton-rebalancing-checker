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

Modes: every recommendation carries ``mode`` ("live" by default, or "replay" for the historical
simulation in ``history.py``). A log holds one mode only. Replay logs take only the automatic
``replay-auto`` approval by ``replay (simulation)`` and can never be marked executed; live logs
reject that status and that approver (it's a system actor), so the human gate is unchanged.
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

from .contract import TRIGGER_IDS, TRIGGER_PRIORITY, RunInput
from .reasons import first, not_fired_line, trigger_summary
from .trades import TradePlan

SCHEMA_VERSION = 1
GENESIS = "0" * 64
SYSTEM_ACTORS = {"", "checker", "system", "auto", "automatic", "bot", "script", "cron",
                 "scheduler", "ai", "agent", "grok", "grok bot", "none", "n/a", "unknown",
                 "replay", "replay (simulation)", "simulation", "replay-auto", "backtest"}

MODE_LIVE, MODE_REPLAY = "live", "replay"
MODES = (MODE_LIVE, MODE_REPLAY)
REPLAY_STATUS = "replay-auto"
REPLAY_APPROVER = "replay (simulation)"

EV_RECOMMENDATION = "recommendation"
EV_APPROVAL = "approval"
EV_EXECUTION = "execution"


class LogIntegrityError(RuntimeError):
    """An existing log line was changed, removed or reordered."""


class ApprovalError(RuntimeError):
    """An approval/execution request breaks the human sign-off rules."""


class LogModeError(ValueError):
    """Live and replay entries must never share a log."""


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
        "d": run.run_date.isoformat(), "a": str(run.asof_date), "ts": run.data_timestamp,
        "w": run.targets.weights, "h": {k: [p.shares, p.price] for k, p in run.holdings.positions.items()},
        "c": run.holdings.cash, "t": [t.id + t.status for t in run.triggers],
    }).encode()).hexdigest()
    return f"{run.run_date.isoformat()}-{digest[:8]}"


@dataclass
class RunStatus:
    run_id: str
    approval_status: str        # pending | approved | rejected | replay-auto (replay logs only)
    approver: str | None
    approved_at: str | None
    approval_note: str
    t3_confirmed: bool
    executed: bool
    executed_by: str | None
    executed_at: str | None


class DecisionLog:
    def __init__(self, path: str | Path, mode: str | None = None):
        """``mode`` is what a NEW (empty) log will hold; for an existing log it must match the
        mode already recorded (default: whatever the log holds, "live" if empty)."""
        self.path = Path(path)
        if mode is not None and mode not in MODES:
            raise LogModeError(f"mode must be one of {MODES}, got {mode!r}")
        self._mode_arg = mode
        self._cache: tuple | None = None   # (n_bytes, sha256 of those bytes, entries, verified upto)
        if mode is not None:
            have = self._recorded_mode()
            if have is not None and have != mode:
                raise LogModeError(f"{self.path} is a {have} log; can't open it as {mode}")

    def _recorded_mode(self) -> str | None:
        for e in self.entries():
            if e.get("event") == EV_RECOMMENDATION:
                return e.get("mode", MODE_LIVE)
        return None

    @property
    def mode(self) -> str:
        return self._recorded_mode() or self._mode_arg or MODE_LIVE

    # -- low level ----------------------------------------------------------
    def entries(self) -> list[dict]:
        """Parsed entries. Cached; only bytes appended since the last read are parsed, and the
        cache is used only if the already-read prefix is byte-identical (SHA-256 checked)."""
        if not self.path.exists():
            self._cache = None
            return []
        data = self.path.read_bytes()
        out: list[dict] = []
        start = 0
        c = self._cache
        if c and len(data) >= c[0] and hashlib.sha256(data[:c[0]]).hexdigest() == c[1]:
            out, start = list(c[2]), c[0]
        line_no = data[:start].count(b"\n")
        for raw in data[start:].split(b"\n"):
            line_no += 1
            if raw.strip():
                try:
                    out.append(json.loads(raw.decode("utf-8")))
                except (json.JSONDecodeError, UnicodeDecodeError) as e:
                    raise LogIntegrityError(f"line {line_no} is not valid JSON: {e}") from e
        # only cache up to the last complete line
        end = data.rfind(b"\n") + 1
        if end == len(data):
            verified = c[3] if (c and start) else 0
            self._cache = (len(data), hashlib.sha256(data).hexdigest(), out, verified)
        return list(out)

    def verify(self) -> int:
        """Check the hash chain. Returns the number of entries."""
        entries = self.entries()
        c = self._cache
        done = min(c[3], len(entries)) if c and c[2] is not None and len(c[2]) == len(entries) else 0
        prev = entries[done - 1]["entry_hash"] if done else GENESIS
        for i in range(done, len(entries)):
            e = entries[i]
            if e.get("seq") != i:
                raise LogIntegrityError(f"entry {i}: seq {e.get('seq')} out of order (line removed or reordered?)")
            if e.get("prev_hash") != prev:
                raise LogIntegrityError(f"entry {i}: prev_hash mismatch (earlier line changed or removed)")
            if _hash(e) != e.get("entry_hash"):
                raise LogIntegrityError(f"entry {i}: content changed after it was written")
            prev = e["entry_hash"]
        if c and len(c[2]) == len(entries):
            self._cache = (c[0], c[1], c[2], len(entries))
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
                   allow_duplicate: bool = False, mode: str | None = None, extra: dict | None = None) -> str:
        """``mode`` defaults to the log's mode; a live log refuses replay rows and vice versa.
        ``extra`` (replay only) is stored under ``replay`` (data sources, proxies, gaps)."""
        mode = mode or self.mode
        if mode not in MODES:
            raise LogModeError(f"mode must be one of {MODES}, got {mode!r}")
        if mode != self.mode:
            raise LogModeError(f"{self.path} is a {self.mode} log; refusing a {mode} row")
        if extra is not None and mode != MODE_REPLAY:
            raise LogModeError("replay metadata is only allowed in a replay log")
        run_id = make_run_id(run, plan)
        if not allow_duplicate and run_id in self.run_ids():
            raise ValueError(f"run {run_id} is already logged (same date, data and targets)")
        ev = {
            "event": EV_RECOMMENDATION,
            "mode": mode,
            "run_id": run_id,
            "run_date": run.run_date.isoformat(),
            "asof_date": run.asof_date.isoformat() if run.asof_date else None,
            "asof_inferred": run.asof_inferred,
            "data_timestamp": run.data_timestamp,
            "input_warnings": list(run.warnings),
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
            "glide_step": run.targets.glide_step,
            "not_fired_summary": not_fired_line(run),
            "settings": {"min_trade_usd": plan.min_trade_usd, "sweep_to": plan.sweep_to,
                         **({"t5_funding": plan.t5_funding} if plan.t5_funding else {}),
                         "fractional": any(not float(t.shares).is_integer() for t in plan.trades)},
            "transfer_to_section_a": plan.transfer_to_section_a,
            "trades": [t.to_dict() for t in plan.trades],
            "residual_cash": plan.residual_cash,
            "no_trade_reason": plan.no_trade_reason,
            "requires_t3_check": any("T3" in t.drivers for t in plan.trades),
            "report_path": report_path,
            # Snapshot at write time; the live status is derived from later events.
            "approval": {"status": "pending", "approver": None, "approved_at": None},
            "executed": False,
        }
        if extra is not None:
            ev["replay"] = extra
        self._append(ev)
        return run_id

    def approve(self, run_id: str, approver: str, *, decision: str = "approved", note: str = "",
                t3_confirmed: bool = False, approved_at: str | None = None) -> dict:
        if decision == REPLAY_STATUS:
            raise ApprovalError(f"'{REPLAY_STATUS}' is only written by the historical replay "
                                "(replay_approve) and is never accepted here")
        if decision not in ("approved", "rejected"):
            raise ApprovalError("decision must be 'approved' or 'rejected'")
        name = _check_human(approver, "approver")
        rec = self.recommendation(run_id)
        if rec.get("mode", MODE_LIVE) != MODE_LIVE or self.mode != MODE_LIVE:
            raise ApprovalError(f"run {run_id} is a replay (simulation) row; human approvals apply "
                                "to live runs only")
        st = self.status(run_id)
        if st.executed:
            raise ApprovalError(f"run {run_id} is already executed; approvals are final")
        if decision == "approved" and rec.get("requires_t3_check") and not t3_confirmed:
            raise ApprovalError("this run has Trigger 3 trades: confirm the failures aren't one-time "
                                "items (t3_confirmed / --t3-confirmed) before approving")
        return self._append({"event": EV_APPROVAL, "run_id": run_id, "decision": decision,
                             "approver": name, "approved_at": approved_at or _now(),
                             "note": note, "t3_confirmed": bool(t3_confirmed)})

    def replay_approve(self, run_id: str) -> dict:
        """Simulation-only approval for a replay row: status 'replay-auto', approver
        'replay (simulation)'. Refused in a live log or for a live row."""
        rec = self.recommendation(run_id)
        if self.mode != MODE_REPLAY or rec.get("mode") != MODE_REPLAY:
            raise ApprovalError(f"'{REPLAY_STATUS}' approvals are only allowed in a replay log")
        if self.status(run_id).approval_status != "pending":
            raise ApprovalError(f"run {run_id} already has a decision")
        return self._append({"event": EV_APPROVAL, "run_id": run_id, "decision": REPLAY_STATUS,
                             "approver": REPLAY_APPROVER, "approved_at": rec["run_date"],
                             "note": "historical replay: trades assumed filled at the month-end close "
                                     "(simulation only; never executed)", "t3_confirmed": False})

    def mark_executed(self, run_id: str, executed_by: str, *, note: str = "",
                      executed_at: str | None = None) -> dict:
        name = _check_human(executed_by, "executed_by")
        rec = self.recommendation(run_id)
        if rec.get("mode", MODE_LIVE) != MODE_LIVE or self.mode != MODE_LIVE:
            raise ApprovalError(f"run {run_id} is a replay (simulation) row; replay rows are never executed")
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
            row = {"run_id": r["run_id"], "run_date": r["run_date"], "asof_date": r.get("asof_date", ""),
                   "data_timestamp": r["data_timestamp"],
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
                yield {"run_id": r["run_id"], "run_date": r["run_date"], "asof_date": r.get("asof_date", ""),
                       "kind": t.get("kind", "rebalance"), "ticker": t["ticker"],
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


# -- Phase 6 export (report/INPUT_SCHEMA.md, "Phase 4 (Jimmy): --phase4 DIR") ------------------
PHASE6_COLUMNS = [
    # required, in schema order
    "run_date", "data_timestamp", "triggers_fired", "reason", "approval_status",
    # recommended, in schema order
    "approved_by", "approved_at", "executed", "section_b_value",
    "trade_ticker", "trade_side", "from_weight", "to_weight", "amount_usd", "shares",
    "t1_sp500_dd", "t1_sp500_close", "t1_sma10", "t1_state",
    "t2_streak_months", "t2_cum_shortfall", "t2_state", "t2_mv_tilt",
    "t3_fails",
    "t4_relpb_z", "t4_relpb_d12", "t4_state",
    "t5_funding_ratio", "t5_projected_gap",
    "t6_step",
    "not_fired_summary",
    # extra columns (allowed by the schema, passed through)
    "asof_date", "run_id", "trade_kind", "t6_glide_fraction",
]


def _blank(v: Any) -> Any:
    return "" if v is None else v


def _phase6_run_fields(r: dict) -> dict:
    """Run-level Phase 6 columns from one recommendation entry."""
    import math
    trig = {t["id"]: t for t in r["triggers"]}
    o = {tid: (trig.get(tid) or {}).get("observed") or {} for tid in TRIGGER_IDS}
    st = {tid: (trig.get(tid) or {}).get("status", "") for tid in TRIGGER_IDS}
    rank = {t: i for i, t in enumerate(TRIGGER_PRIORITY)}
    fired = sorted(r.get("triggers_fired") or [], key=lambda t: rank.get(t, 99))

    d12 = first(o["T4"], "t4_relpb_d12")
    if d12 is None:  # older Phase 2 output: simple 12-month change -> log change
        simple = first(o["T4"], "rise_12m_pct", "rise_12m")
        d12 = round(math.log1p(float(simple)), 6) if simple is not None else None
    tilt = (r.get("target_notes") or {}).get("t2_mv_tilt_pp")
    names = o["T3"].get("names") or {}
    gs = r.get("glide_step") or {}
    t6 = o["T6"].get("step_label") or (
        f"{o['T6']['step']} of {o['T6'].get('steps')}" if o["T6"].get("step") is not None and st["T6"] != "not_scheduled"
        else (f"{gs['quarter']} of {gs['of']}" if gs.get("quarter") is not None else ""))
    if st["T6"] == "not_scheduled":
        t6 = ""
    return {
        "triggers_fired": ";".join(fired),
        "section_b_value": r["section_b_value"],
        "t1_sp500_dd": _blank(first(o["T1"], "t1_sp500_dd", "drawdown")),
        "t1_sp500_close": _blank(first(o["T1"], "t1_sp500_close", "sp500_close")),
        "t1_sma10": _blank(first(o["T1"], "t1_sma10", "sp500_ma10")),
        "t1_state": o["T1"].get("stage_after") or st["T1"],
        "t2_streak_months": _blank(o["T2"].get("months_trailing")),
        "t2_cum_shortfall": _blank(o["T2"].get("total_difference")),
        "t2_state": st["T2"],
        "t2_mv_tilt": "" if tilt is None else round(float(tilt) / 100.0, 6),
        "t3_fails": ";".join(f"{n}:{d.get('failed', d.get('fails', ''))}" for n, d in names.items()),
        "t4_relpb_z": _blank(first(o["T4"], "t4_relpb_z", "zscore")),
        "t4_relpb_d12": _blank(d12),
        "t4_state": st["T4"],
        "t5_funding_ratio": _blank(o["T5"].get("funded_ratio")),
        "t5_projected_gap": _blank(o["T5"].get("projected_gap")),
        "t6_step": t6,
        # Phase 3 glide_step.fraction: the share of the IPS -> end-mix move applied (blank if not given)
        "t6_glide_fraction": ("" if t6 == "" or gs.get("fraction") is None
                              else round(float(gs["fraction"]), 6)),
        "not_fired_summary": r.get("not_fired_summary", ""),
        "asof_date": r.get("asof_date") or "",
        "run_id": r["run_id"],
    }


REPLAY_EXTRA_COLUMNS = ["mode", "data_notes"]
_LIVE_PHASE6_DIR = (Path(__file__).resolve().parent / "phase4-export").resolve()


def _data_notes(r: dict) -> str:
    """Replay rows: which inputs came from proxies and which triggers were skipped for missing data."""
    x = r.get("replay") or {}
    parts = []
    if x.get("price_proxies"):
        parts.append("prices by proxy: " + ", ".join(f"{k}={v}" for k, v in sorted(x["price_proxies"].items())))
    if x.get("t2_proxy"):
        parts.append(f"T2 returns by proxy: {x['t2_proxy']}")
    if x.get("skipped"):
        parts.append("skipped: " + "; ".join(f"{k} ({v})" for k, v in sorted(x["skipped"].items())))
    return " | ".join(parts)


def phase6_rows(log: "DecisionLog", columns: list[str] | None = None) -> list[dict]:
    columns = columns or PHASE6_COLUMNS
    rows = []
    for r in log._recs():
        s = log.status(r["run_id"])
        base = {"run_date": r["run_date"], "data_timestamp": r["data_timestamp"],
                "mode": r.get("mode", MODE_LIVE), "data_notes": _data_notes(r),
                "approval_status": s.approval_status, "approved_by": s.approver or "",
                "approved_at": s.approved_at or "", "executed": s.executed, **_phase6_run_fields(r)}
        trades = r["trades"] or [None]
        for t in trades:
            row = dict(base)
            if t is None:  # a run with no trades = one row with blank trade fields
                row.update(reason=r.get("no_trade_reason") or "No trades: holdings already at target.",
                           trade_ticker="", trade_side="", from_weight="", to_weight="", amount_usd="",
                           shares="", trade_kind="")
            else:
                row.update(reason=t["reason"], trade_ticker=t["ticker"], trade_side=t["side"],
                           from_weight=round(t["from_weight"], 6), to_weight=round(t["to_weight"], 6),
                           amount_usd=t["amount"], shares=t["shares"], trade_kind=t.get("kind", "rebalance"))
            rows.append({c: row.get(c, "") for c in columns})
    return rows


def export_phase6(log: "DecisionLog", out_dir: str | Path, filename: str = "decision_log.csv") -> Path:
    """Write DIR/<filename> (default decision_log.csv) for ``generate_report.py --phase4 DIR``.
    Rebuilt from the append-only JSONL each time (approval columns reflect the latest approval
    events). A replay log gets the extra ``mode`` and ``data_notes`` columns at the end; a live
    log's columns are unchanged."""
    log.verify()
    if log.mode == MODE_REPLAY and filename == "decision_log.csv" and \
            Path(out_dir).resolve() == _LIVE_PHASE6_DIR:
        raise LogModeError(f"refusing to write replay rows to {_LIVE_PHASE6_DIR}/decision_log.csv (the "
                           "live/sample file); use the replay filename or another directory")
    cols = PHASE6_COLUMNS + (REPLAY_EXTRA_COLUMNS if log.mode == MODE_REPLAY else [])
    out = Path(out_dir) / filename
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(phase6_rows(log, cols))
    os.replace(tmp, out)
    return out
