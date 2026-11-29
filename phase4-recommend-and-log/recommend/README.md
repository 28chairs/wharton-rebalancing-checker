# Phase 4: recommendations and decision log (`checker/recommend/`)

Turns Phase 2 trigger results + Phase 3 target weights into: a trade list (dollars and whole
shares), a plain-English reason per trade, a "not fired" summary, a Markdown/text report, and an
append-only decision log with a human approval gate and CSV export (PRD §7, §8, §11 Phase 4).
Pure Python 3.11+, no dependencies (tests use pytest). It never places trades.

## Run it
```bash
cd /workspace/wharton/checker
python3 -m recommend run --input recommend/tests/fixtures/quarterly_t6_t2.json --dry-run   # print only
python3 -m recommend run --input run.json                 # writes reports/report-<run_id>.md + log entry
python3 -m recommend approve <run_id> --approver "Laura Gao" [--note ".."] [--t3-confirmed] [--reject]
python3 -m recommend execute <run_id> --by "Claire Huang"  # refused unless a person approved
python3 -m recommend status <run_id>
python3 -m recommend export-csv --out log/runs.csv [--kind runs|trades|events]
python3 -m recommend verify                                # check the hash chain
# options: --log PATH (default log/decision_log.jsonl), run --min-trade USD, run --fractional
```
Tests: `/workspace/venvs/wharton-checker/bin/pytest -q recommend` (the repo's `pyproject.toml`
only lists `tests/`, so pass the path). Python API: `recommend.pipeline.run_check(run_input)`.

## Input contract (`contract.py`, one `RunInput` per run, JSON or Python)
```jsonc
{
  "run_date": "2031-01-02", "data_timestamp": "2030-12-31T16:00:00-05:00",
  "run_type": "quarterly",            // quarterly | monthly | event
  "rebalance_due": true,              // optional: Phase 2 EngineResult.rebalance_due
  "rebalance_reasons": ["quarter-end rebalance", "T2 changed state"],
  "section_a_value": 418900.0,        // optional, read only
  "holdings": {"cash": 850.0, "positions": {"SPMO": {"shares": 529, "price": 124.0}, ...}},
  "triggers": [                       // Phase 2 TriggerResult.to_dict(), one per T1..T6
    {"trigger": "T2", "status": "fired", "active": true, "state_changed": true,
     "reason": "T2 fired: ...", "values": {"months_trailing": 3, "total_difference": -0.018, "end_month": "2031-07"}}
  ],
  "targets": {                        // Phase 3 optimize.adapters.to_phase4_targets()
    "weights": {"SPMO": 0.20, "QUAL": 0.52, ...},      // fractions, sum to 1
    "base": "glide", "base_weights": {...},             // targets before T1/T4/T2/T3
    "adjustments": [{"trigger": "T2", "ticker": "SPMO", "delta": -0.10, "note": "..."}],
    "glide_step": {"quarter": 2, "of": 10}, "transfer_to_section_a": 0.0, "notes": {...}
  }
}
```
- Statuses are Phase 2's: `fired, active, released, not_fired, watch, pending_review, skipped, not_scheduled`.
  A trigger Phase 2 didn't report is filled in as `skipped` ("no result from trigger engine"), never guessed.
- Values follow Phase 2 units (fractions; ROE change in points). Holdings need shares **and** prices.
- Validation (`ContractError`): weights 0–100% and sum to 1, sleeve names ≤ 3%, only the 14 Section B
  names (no Section A, no new picks), no negative shares or cash, transfer only in January 2033, ≤ B,
  and only with T5 fired.
- `adapters.py` builds a `RunInput` from the real phases: `triggers_from_engine(EngineResult)`,
  `targets_from_phase3(TargetResult | dict)`, `holdings_from_values(dollars, prices)`,
  `holdings_from_phase1_snapshot(snapshots/latest)`, `build_run_input(...)`.

## Trade rules (`trades.py`)
- Target shares = floor(weight × investable value ÷ price): whole shares, never overspends (no
  leverage). Leftover is shown as residual cash. `--fractional` uses 4-dp shares.
- Investable value = Section B value − T5 transfer. A held name missing from targets is sold.
- "No signal, no trade": trades only at a quarterly run or when a trigger changes state
  (`fired`/`released`), or as `rebalance_due` says. An `active` hold alone off-quarter makes no trades.
- Sells are listed first. `--min-trade` skips small trades and trims buys if cash runs short.
- Reasons split target − current into each trigger adjustment, the T6 glide step, the T5 transfer,
  a released trigger, and drift, biggest first, with the trigger's input values.

## Decision log (`decision_log.py`, `log/decision_log.jsonl`)
One JSON object per line, never rewritten. Events:
- `recommendation`: run_id, run_date, data_timestamp, run_type, section values, every trigger's
  status/values/summary/detail, target weights, trades with reasons, residual cash,
  `requires_t3_check`, and `approval: {status: "pending"}`, `executed: false` (snapshot at write time).
- `approval`: run_id, decision (approved/rejected), approver, approved_at, note, t3_confirmed.
- `execution`: run_id, executed_by, executed_at, approved_by, note.

Each line has `seq`, `prev_hash`, `entry_hash` (SHA-256 chain). Edited, deleted or reordered lines
fail `verify()` and block further appends. The current status of a run is derived from its latest events.

**Gate:** `mark_executed` is refused unless the latest approval is `approved` by a named person
(blank or system names such as "checker", "auto" or "bot" are rejected). A run can't be executed
twice or re-decided after execution. Runs with Trigger 3 trades need `--t3-confirmed` (the PRD's
one-time-item check). CSV exports: `runs` (one row per run, T1–T6 status/values, trades, reasons,
approval, execution), `trades` (one row per trade), `events` (raw log).

## Files
`contract.py` input contract and guardrails · `trades.py` trade list · `reasons.py` reason and
not-fired text · `report.py` Markdown and Section 7 text · `decision_log.py` log, gate and CSV ·
`adapters.py` Phase 1/2/3 glue · `pipeline.py` one-call run · `__main__.py` CLI ·
`tests/` pytest, with `tests/fixtures/make_fixtures.py` to regenerate the JSON fixtures ·
`examples/` sample reports.
