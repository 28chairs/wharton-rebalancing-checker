"""One-call entry point: input -> trade plan -> report file -> decision log entry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Phase4Config
from .contract import RunInput
from .decision_log import DecisionLog, make_run_id
from .report import render_markdown
from .trades import TradePlan, build_trade_plan

CHECKER_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG = CHECKER_DIR / "log" / "decision_log.jsonl"
DEFAULT_REPORT_DIR = CHECKER_DIR / "reports"
# Phase 6 reads this with `generate_report.py --phase4 DIR` (report/INPUT_SCHEMA.md).
# Note: a folder named "out" is rebuilt-output only; regenerate with `python -m recommend export-phase6`.
DEFAULT_PHASE6_DIR = Path(__file__).resolve().parent / "out" / "phase4"


@dataclass
class RunResult:
    run_id: str
    plan: TradePlan
    report_md: str
    report_path: Path | None


def run_check(run: RunInput, *, log_path: str | Path = DEFAULT_LOG,
              report_dir: str | Path | None = DEFAULT_REPORT_DIR, cfg: Phase4Config | None = None,
              record: bool = True) -> RunResult:
    cfg = cfg or Phase4Config()
    plan = build_trade_plan(run, cfg)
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
