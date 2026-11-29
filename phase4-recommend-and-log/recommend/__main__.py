"""CLI. Run from the checker/ directory:  python -m recommend <command> ...

  run         --input run.json [--log L] [--reports DIR] [--min-trade 0] [--fractional] [--dry-run]
  approve     RUN_ID --approver "Name" [--reject] [--note ".."] [--t3-confirmed]
  execute     RUN_ID --by "Name" [--note ".."]          (refused unless a person approved)
  status      RUN_ID
  export-csv  --out file.csv [--kind runs|trades|events]
  verify      check the log's hash chain
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import asdict

from .contract import ContractError, load_run_input
from .decision_log import ApprovalError, DecisionLog, LogIntegrityError
from .pipeline import DEFAULT_LOG, DEFAULT_REPORT_DIR, run_check
from .report import render_text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m recommend", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--log", default=str(DEFAULT_LOG), help="decision log path (JSONL)")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run")
    r.add_argument("--input", required=True)
    r.add_argument("--reports", default=str(DEFAULT_REPORT_DIR))
    r.add_argument("--min-trade", type=float, default=0.0)
    r.add_argument("--fractional", action="store_true")
    r.add_argument("--dry-run", action="store_true", help="print report, don't write log or report file")

    a = sub.add_parser("approve")
    a.add_argument("run_id")
    a.add_argument("--approver", required=True)
    a.add_argument("--reject", action="store_true")
    a.add_argument("--note", default="")
    a.add_argument("--t3-confirmed", action="store_true")

    e = sub.add_parser("execute")
    e.add_argument("run_id")
    e.add_argument("--by", required=True)
    e.add_argument("--note", default="")

    s = sub.add_parser("status")
    s.add_argument("run_id")

    x = sub.add_parser("export-csv")
    x.add_argument("--out", required=True)
    x.add_argument("--kind", choices=["runs", "trades", "events"], default="runs")

    sub.add_parser("verify")
    args = p.parse_args(argv)
    log = DecisionLog(args.log)

    try:
        if args.cmd == "run":
            run = load_run_input(args.input)
            res = run_check(run, log_path=args.log, report_dir=None if args.dry_run else args.reports,
                            min_trade_usd=args.min_trade, fractional=args.fractional, record=not args.dry_run)
            print(render_text(run, res.plan))
            print(f"\nRun ID: {res.run_id}" + ("  (dry run, not logged)" if args.dry_run else ""))
            if res.report_path:
                print(f"Report: {res.report_path}")
        elif args.cmd == "approve":
            ev = log.approve(args.run_id, args.approver, decision="rejected" if args.reject else "approved",
                             note=args.note, t3_confirmed=args.t3_confirmed)
            print(f"{ev['decision']} by {ev['approver']} at {ev['approved_at']} (log seq {ev['seq']})")
        elif args.cmd == "execute":
            ev = log.mark_executed(args.run_id, args.by, note=args.note)
            print(f"marked executed by {ev['executed_by']} at {ev['executed_at']} "
                  f"(approved by {ev['approved_by']}; log seq {ev['seq']})")
        elif args.cmd == "status":
            for k, v in asdict(log.status(args.run_id)).items():
                print(f"{k}: {v}")
        elif args.cmd == "export-csv":
            print(log.export_csv(args.out, kind=args.kind))
        elif args.cmd == "verify":
            print(f"OK: {log.verify()} entries, hash chain intact")
    except (ContractError, ApprovalError, LogIntegrityError, KeyError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
