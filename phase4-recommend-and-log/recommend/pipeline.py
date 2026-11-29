"""One-call entry point: input -> trade plan -> report file -> decision log entry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contract import RunInput
from .decision_log import DecisionLog, make_run_id
from .report import render_markdown
from .trades import TradePlan, build_trade_plan

CHECKER_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG = CHECKER_DIR / "log" / "decision_log.jsonl"
DEFAULT_REPORT_DIR = CHECKER_DIR / "reports"


@dataclass
class RunResult:
    run_id: str
    plan: TradePlan
    report_md: str
    report_path: Path | None


def run_check(run: RunInput, *, log_path: str | Path = DEFAULT_LOG,
              report_dir: str | Path | None = DEFAULT_REPORT_DIR, min_trade_usd: float = 0.0,
              fractional: bool = False, record: bool = True) -> RunResult:
    plan = build_trade_plan(run, min_trade_usd=min_trade_usd, fractional=fractional)
    run_id = make_run_id(run, plan)
    md = render_markdown(run, plan, run_id=run_id, status="PENDING HUMAN APPROVAL")
    report_path = None
    if report_dir is not None:
        report_path = Path(report_dir) / f"report-{run_id}.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(md, encoding="utf-8")
    if record:
        DecisionLog(log_path).record_run(run, plan, report_path=str(report_path) if report_path else None)
    return RunResult(run_id, plan, md, report_path)
