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
python3 -m recommend export-phase6 [--out-dir DIR]         # Phase 6 decision_log.csv (see below)
# global: --log PATH (default log/decision_log.jsonl)
# run options: --config FILE  --min-trade USD  --fractional | --whole-shares  --sweep-to TICKER | --no-sweep
```
Tests: `/workspace/venvs/wharton-checker/bin/pytest -q recommend` (the repo's `pyproject.toml`
only lists `tests/`, so pass the path). Python API: `recommend.pipeline.run_check(run_input)`.

## Settings (`config.py`, `recommend.toml`)
Defaults: whole shares, **$100 minimum trade**, **sweep leftover cash into SGOV** in whole shares,
ten-step glide from 2030-10-01. Precedence is CLI flag, then the TOML file (`--config`, default
`recommend/recommend.toml`), then the defaults. The settings used are stored in each log entry.

## Input contract (`contract.py`, one `RunInput` per run, JSON or Python)
```jsonc
{
  "asof_date": "2030-12-31",          // data date (quarter-/month-end)
  "run_date": "2031-01-02",           // checker run date = next trading day
  "data_timestamp": "2030-12-31T16:00:00-05:00",
  "run_type": "quarterly",            // quarterly | monthly | event; derived from asof_date if omitted
  "rebalance_due": true,              // optional: Phase 2 EngineResult.rebalance_due
  "rebalance_reasons": ["quarter-end rebalance", "T2 changed state"],
  "section_a_value": 418900.0,        // optional, read only
  "holdings": {"cash": 850.0, "positions": {"SPMO": {"shares": 529, "price": 124.0}, ...}},
  "triggers": [                       // Phase 2 TriggerResult.to_dict(), one per T1..T6
    {"trigger": "T2", "status": "fired", "active": true, "state_changed": true,
     "reason": "T2 fired: ...", "values": {"months_trailing": 3, "total_difference": -0.018, "end_month": "2031-07"}}
    // T1 values use DATA_FORMATS v1.1 names: t1_sp500_dd (positive), t1_sp500_close, t1_sma10, above_sma10;
    // T4: t4_relpb_z, t4_relpb_d12 (log change), rise_12m_pct
  ],
  "targets": {                        // Phase 3 optimize.adapters.to_phase4_targets()
    "weights": {"SPMO": 0.20, "QUAL": 0.52, ...},      // fractions, sum to 1
    "base": "glide", "base_weights": {...},             // targets before T1/T4/T2/T3
    "adjustments": [{"trigger": "T2", "ticker": "SPMO", "delta": -0.10, "note": "..."}],
    "glide_step": {"quarter": 2, "of": 10}, "transfer_to_section_a": 0.0, "notes": {...}
  }
}
```
- **Dates:** `asof_date` is the data date and `run_date` is the next trading day. Quarter-end logic
  (`run_type`, "is this a quarterly rebalance") keys off `asof_date`. The expected glide step
  (Q4 2030 = 1 … January 2033 = 10) and the January-2033 transfer rule key off `run_date`. If
  `asof_date` is missing it's inferred as the weekday before `run_date`, with a warning. A
  `run_date` that isn't the next NYSE trading day (Phase 2's calendar), or a Phase 3 glide step that
  doesn't match `run_date`, adds a warning shown in the report and stored in the log. `asof_date`
  after `run_date` is an error.
- Statuses are Phase 2's: `fired, active, released, not_fired, watch, pending_review, skipped, not_scheduled`.
  A trigger Phase 2 didn't report is filled in as `skipped` ("no result from trigger engine"), never guessed.
- Values follow Phase 2 units (fractions; ROE change in points). Holdings need shares **and** prices.
- Validation (`ContractError`): weights 0–100% and sum to 1, sleeve names ≤ 3%, only the 14 Section B
  names (no Section A, no new picks), no negative shares or cash, transfer only in January 2033, ≤ B,
  and only with T5 fired.
- `adapters.py` builds a `RunInput` from the real phases: `triggers_from_engine(EngineResult)` (reads
  the engine's `asof_date` and `run_date`), `targets_from_phase3(TargetResult | dict)`,
  `holdings_from_values(dollars, prices)`, `holdings_from_phase1_snapshot(snapshots/latest)`,
  `build_run_input(...)`. **Phase 3 is the only source of target weights.** The old Phase 2 weights
  fallback has been removed, because the trigger engine no longer emits weights.

## Trade rules (`trades.py`)
- Target shares = floor(weight × investable value ÷ price): whole shares, never overspends (no
  leverage). `--fractional` uses 4-dp shares.
- Trades under the minimum ($100) are skipped and listed in the report. If that leaves too little
  cash, the biggest buys are trimmed a share at a time.
- **Cash sweep:** leftover cash buys whole SGOV shares, shown as its own last row ("Buy SGOV (cash
  sweep)") with a reason giving the leftover amount and SGOV's resulting weight. It also obeys the
  minimum. What's still left after it (less than one share) is shown as residual cash.
- A held name missing from targets is sold.
- **T5 (January 2033), current behavior, pending Claire's confirmation:** investable value = Section B
  value − transfer. Phase 3's post-transfer target weights (the 10/50/5/35 end mix) are applied to
  that remaining value and every line is traded to its target. **Phase 4 does not sell SGOV first.**
  The transfer cash comes from whichever lines are above their post-transfer targets: in the fixture,
  SGOV ≈ $14.9k, QUAL ≈ $21.2k, SPMO ≈ $4.3k and small sleeve sales. Phase 3's `plan_transfer`
  (SGOV-first sale list) is passed through in the notes only. Weights in a T5 run are shown as % of
  the post-transfer value.
- "No signal, no trade": trades only at a quarterly run or when a trigger changes state
  (`fired`/`released`), or as `rebalance_due` says. An `active` hold alone off-quarter makes no trades.
- Sells are listed first. `--min-trade` skips small trades and trims buys if cash runs short.
- Reasons split target − current into each trigger adjustment, the T6 glide step, the T5 transfer,
  a released trigger, and drift, biggest first, with the trigger's input values.

## Decision log (`decision_log.py`, `log/decision_log.jsonl`)
One JSON object per line, never rewritten. Events:
- `recommendation`: run_id, run_date, asof_date (+ asof_inferred), data_timestamp, input_warnings,
  run_type, settings (min trade, sweep, fractional), glide_step, not_fired_summary, section values, every trigger's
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

## Phase 6 export (`--phase4 DIR`)
`python -m recommend export-phase6 [--out-dir DIR]` writes `DIR/decision_log.csv` in the
`report/INPUT_SCHEMA.md` layout. The default DIR is `recommend/phase4-export/`. It has one row per
recommended trade, and a run with no trades is one row with blank trade fields. The columns are the
5 required ones in schema order, then the recommended ones in schema order, then extras (`asof_date`,
`run_id`, `trade_kind`). Fractions are decimals; `t1_sp500_dd` is a positive drawdown; `t4_relpb_d12`
is a log change; `t2_mv_tilt` is a fraction; `t6_step` is like `2 of 10`; `triggers_fired` lists the
triggers in effect (fired or active), `;`-joined in PRD priority order, so released triggers are
excluded. The file is rebuilt from the JSONL log on each export, so approval columns show the latest
approval events. The schema asks for nothing else in DIR. Because `out/` is treated as rebuildable
output on this box, re-run the export if it's ever missing.

The current file in `phase4-export/` was built from the 8 fixture runs
(`examples/sample_decision_log.jsonl`, all pending). It's sample data, not live checker runs.

## Files
`config.py` + `recommend.toml` settings · `contract.py` input contract, dates and guardrails · `trades.py` trade list · `reasons.py` reason and
not-fired text · `report.py` Markdown and Section 7 text · `decision_log.py` log, gate and CSV ·
`adapters.py` Phase 1/2/3 glue · `pipeline.py` one-call run · `__main__.py` CLI ·
`tests/` pytest, with `tests/fixtures/make_fixtures.py` to regenerate the JSON fixtures ·
`examples/` sample reports.
