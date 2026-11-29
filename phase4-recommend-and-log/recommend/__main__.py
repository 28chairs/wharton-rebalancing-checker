"""CLI. Run from the checker/ directory:  python -m recommend <command> ...

  run         --input run.json [--reports DIR] [--config recommend.toml] [--min-trade USD]
              [--fractional | --whole-shares] [--sweep-to TICKER | --no-sweep] [--dry-run]
              [--t5-funding proportional_overweight|sgov_first|full_rebalance]   (Jan 2033 transfer only)
  approve     RUN_ID --approver "Name" [--reject] [--note ".."] [--t3-confirmed]
  execute     RUN_ID --by "Name" [--note ".."]          (refused unless a person approved)
  status      RUN_ID
  export-csv  --out file.csv [--kind runs|trades|events]
  export-phase6 [--out-dir DIR]                     Phase 6 decision_log.csv (report/INPUT_SCHEMA.md)
  verify      check the log's hash chain
  replay      [--start 1996-01] [--end 2026-09] [--replay-log PATH] [--out-dir DIR] [--csv-name NAME]
              [--overwrite] [--no-compare] [--phase6-dir DIR]
              historical replay (simulation): Phase 1 -> trigger_engine -> optimize -> recommend,
              own log (mode=replay, 'replay-auto'), Phase 6 CSV, and replay_vs_research.md.
              One command rebuilds everything:  python -m recommend replay --overwrite
  export-replay [--replay-log PATH] [--out-dir DIR] [--csv-name NAME] [--phase6-dir DIR]
              rebuild the replay CSV from the replay log (never writes decision_log.csv)
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import asdict, replace

from .config import load_config
from .contract import ContractError, load_run_input
from .decision_log import ApprovalError, DecisionLog, LogIntegrityError, export_phase6
from .pipeline import DEFAULT_LOG, DEFAULT_PHASE6_DIR, DEFAULT_REPORT_DIR, run_check
from .report import render_text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m recommend", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--log", default=str(DEFAULT_LOG), help="decision log path (JSONL)")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run")
    r.add_argument("--input", required=True)
    r.add_argument("--reports", default=str(DEFAULT_REPORT_DIR))
    r.add_argument("--config", help="TOML settings file (default recommend/recommend.toml)")
    r.add_argument("--min-trade", type=float, default=None, help="minimum trade in USD (default 100)")
    g = r.add_mutually_exclusive_group()
    g.add_argument("--fractional", dest="fractional", action="store_true", default=None)
    g.add_argument("--whole-shares", dest="fractional", action="store_false")
    s2 = r.add_mutually_exclusive_group()
    s2.add_argument("--sweep-to", default=None, help="sweep leftover cash into this ticker (default SGOV)")
    s2.add_argument("--no-sweep", action="store_true", help="leave leftover cash uninvested")
    r.add_argument("--dry-run", action="store_true", help="print report, don't write log or report file")
    r.add_argument("--t5-funding", choices=["proportional_overweight", "sgov_first", "full_rebalance"], default=None,
                   help="how the January 2033 T5 transfer is raised (default proportional_overweight, the "
                        "Claire-approved deviation from PRD §T5; see t5_funding.py)")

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

    p6 = sub.add_parser("export-phase6")
    p6.add_argument("--out-dir", default=str(DEFAULT_PHASE6_DIR))

    sub.add_parser("verify")

    from .history import DEFAULT_REPLAY_CSV, DEFAULT_REPLAY_LOG, DEFAULT_REPLAY_PHASE6_DIR
    rp = sub.add_parser("replay")
    rp.add_argument("--start", default="1996-01")
    rp.add_argument("--end", default="2026-09")
    rp.add_argument("--replay-log", default=str(DEFAULT_REPLAY_LOG))
    rp.add_argument("--out-dir", default=str(DEFAULT_PHASE6_DIR))
    rp.add_argument("--csv-name", default=DEFAULT_REPLAY_CSV)
    rp.add_argument("--overwrite", action="store_true", help="rebuild the replay log from scratch")
    rp.add_argument("--no-compare", action="store_true", help="skip the research-engine comparison")
    rp.add_argument("--phase6-dir", default=str(DEFAULT_REPLAY_PHASE6_DIR),
                    help="also write DIR/decision_log.csv (replay rows) for generate_report.py --phase4 DIR "
                         "(default recommend/phase4-replay; '' to skip)")
    xr = sub.add_parser("export-replay")
    xr.add_argument("--replay-log", default=str(DEFAULT_REPLAY_LOG))
    xr.add_argument("--out-dir", default=str(DEFAULT_PHASE6_DIR))
    xr.add_argument("--csv-name", default=DEFAULT_REPLAY_CSV)
    xr.add_argument("--phase6-dir", default=None,
                    help="also write DIR/decision_log.csv with the replay rows, for generate_report.py "
                         "--phase4 DIR (refused for recommend/phase4-export, which holds the sample file)")
    args = p.parse_args(argv)
    log = DecisionLog(args.log)

    try:
        if args.cmd == "run":
            cfg = load_config(args.config).with_overrides(min_trade_usd=args.min_trade,
                                                          fractional=args.fractional, sweep_to=args.sweep_to,
                                                          t5_funding=args.t5_funding)
            if args.no_sweep:
                cfg = replace(cfg, sweep_to=None)
            run = load_run_input(args.input, cfg)
            res = run_check(run, log_path=args.log, report_dir=None if args.dry_run else args.reports,
                            cfg=cfg, record=not args.dry_run)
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
        elif args.cmd == "export-phase6":
            print(export_phase6(log, args.out_dir))
        elif args.cmd == "verify":
            print(f"OK: {log.verify()} entries, hash chain intact")
        elif args.cmd == "replay":
            from pathlib import Path
            from .history import compare_with_research, comparison_markdown, max_drawdown, run_replay
            res = run_replay(args.start, args.end, log_path=Path(args.replay_log), csv_dir=Path(args.out_dir),
                             csv_name=args.csv_name, overwrite=args.overwrite)
            dd = max_drawdown(res.values)
            print(f"replay {args.start}..{args.end}: {res.runs} runs logged over {res.months} months "
                  f"in {res.runtime_s:.1f} s")
            print(f"log: {res.log_path}  ({DecisionLog(res.log_path).verify()} entries, hash chain intact)")
            print(f"csv: {res.csv_path}")
            if args.phase6_dir:
                print(f"phase6 dir: {export_phase6(DecisionLog(res.log_path), args.phase6_dir)}")
            print(f"max drawdown {dd[0] * 100:.1f}% ({dd[1]} -> {dd[2]})")
            print("skipped: " + ("; ".join(f"{k} {len(v)} months" for k, v in res.skipped.items()) or "none"))
            if not args.no_compare:
                md = comparison_markdown(compare_with_research(res, args.start, args.end), res)
                out = Path(res.log_path).with_name("replay_vs_research.md")
                out.write_text(md)
                print(f"comparison: {out}")
        elif args.cmd == "export-replay":
            from .decision_log import MODE_REPLAY
            rlog = DecisionLog(args.replay_log, mode=MODE_REPLAY)
            print(export_phase6(rlog, args.out_dir, args.csv_name))
            if args.phase6_dir:
                print(export_phase6(rlog, args.phase6_dir))
    except (ContractError, ApprovalError, LogIntegrityError, KeyError, ValueError, FileExistsError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
