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
#              --t5-funding proportional_overweight | sgov_first | full_rebalance   (January 2033 transfer run only)
```
Tests: `/workspace/venvs/wharton-checker/bin/pytest -q recommend` (the repo's `pyproject.toml`
only lists `tests/`, so pass the path). Python API: `recommend.pipeline.run_check(run_input)`.

## Settings (`config.py`, `recommend.toml`)
Defaults: whole shares, **$100 minimum trade**, **sweep leftover cash into SGOV** in whole shares,
ten calendar glide quarters from 2030-10-01 (used only to check Phase 3's quarter label), and
**`t5_funding = "proportional_overweight"`** for the January 2033 transfer (see T5 below). Precedence is CLI flag, then the TOML file (`--config`, default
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
    "glide_step": {"quarter": 2, "of": 10, "fraction": 0.0741, "mode": "research_monthly",
                   "research_month": 35, "evaluated_month": "2030-12"},
    "transfer_to_section_a": 0.0, "notes": {...}
  }
}
```
- **Dates:** `asof_date` is the data date and `run_date` is the next trading day. Quarter-end logic
  (`run_type`, "is this a quarterly rebalance") keys off `asof_date`. The expected glide quarter
  label (Q4 2030 = 1 … January 2033 = 10) and the January-2033 transfer rule key off `run_date`. If
  `asof_date` is missing it's inferred as the weekday before `run_date`, with a warning. A
  `run_date` that isn't the next NYSE trading day (Phase 2's calendar), or a Phase 3 glide quarter that
  doesn't match `run_date`, adds a warning shown in the report and stored in the log. `asof_date`
  after `run_date` is an error.
- **Glide (T6):** Phase 3 decides how far along the glide the targets are. Its default
  `research_monthly` mode uses fraction = (month − 33)/27 at the latest quarter-end data month,
  e.g. 2/27 for the 2031-01-02 trade and 26/27 (not 1) for January 2033. `glide_step.quarter`/`of` is
  only the calendar quarter of the trade; it is not the share applied. Reasons and the report show
  the fraction in plain English, e.g. "T6 sets base 33.1% (IPS 35.0%; now 30.8%): glide 7.4% (2/27) of the way from the starting IPS mix to
  SPMO 10 / QUAL 50 / SGOV 35 / growth 5 (research schedule as of December 2030; quarter 2 of 10 of
  the glide period)". At quarter 10 with a fraction below 1 they add that the full end mix arrives
  with the next quarter-end trade. If `fraction` is missing, the text falls back to "glide toward …
  (quarter 2 of 10 of the glide period; Phase 3 gave no glide fraction)".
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
  cash, the biggest buys are trimmed a share at a time. A buy trimmed below the minimum is dropped.
  The one exception to the minimum: if a T5 transfer can't be funded because the minimum skipped a
  sell, the biggest skipped sell is put back. It's listed as "Kept although under the minimum,
  because the T5 transfer needs the cash" (`TradePlan.forced_small`). This only happens with
  minimums far above $100; the fixtures never hit it at the default.
- **Cash sweep, netted (default on):** cash left over after whole-share rounding buys whole SGOV
  shares, and those shares are **netted into SGOV's own trade**. Each run has at most one SGOV row and
  never both sells and buys SGOV. `trade_kind` / `Trade.kind` says what the row is:
  - `rebalance`: an ordinary trade (also SGOV when there's no leftover to sweep);
  - `rebalance+sweep`: SGOV's rebalance or trigger trade with the sweep netted in. The label is
    "Sell SGOV (net, incl. sweep)" / "Buy SGOV (net, incl. sweep)". The reason is the rebalance or
    trigger reason, then " | Cash sweep netted in: $X left over after whole-share rounding adds n
    SGOV; the rebalance alone would sell m, so the single net trade is sell m−n (SGOV ends at a% vs
    b% target)". `to_weight` is Phase 3's target and `post_trade_weight` the weight actually reached;
  - `sweep`: SGOV had no rebalance part, so the row is only the sweep. The label is "Buy SGOV (cash
    sweep)", it's the last row, and `to_weight` is SGOV's weight after the sweep.

  The $100 minimum applies to the **net** SGOV trade, not to the rebalance part on its own.
  **If the net is under the minimum, SGOV is left unchanged.** The report says so ("SGOV left
  unchanged: the net SGOV trade … is under the minimum; the cash stays uninvested") and SGOV is
  listed as skipped. If leaving SGOV alone would overspend (because its sale was funding buys), the
  biggest buys are trimmed as above. The cash isn't swept a second time. With whole SGOV shares
  (~$100.71) and the $100 minimum this can't happen, because any non-zero net is at least one share.
  It only matters with fractional shares or a higher minimum. If the sweep exactly cancels an SGOV
  sale, there is no SGOV trade and the report says so. What's left after the sweep (less than one
  share) is residual cash.
- **`--no-sweep` (or `sweep_to = ""`):** unchanged from before. SGOV is an ordinary line with its own
  minimum check, there's no sweep, and leftover cash stays as residual cash. `--sweep-to TICKER` nets
  into that ticker instead.
- A held name missing from targets is sold.
- **T5 (January 2033) transfer funding, setting `t5_funding`** (`recommend.toml`, `--t5-funding`;
  code and full rules in `t5_funding.py`). Investable value = Section B value − transfer, and weights in
  a T5 run are % of that post-transfer value. Phase 3's post-transfer targets (fraction 26/27: SPMO
  10.93 / QUAL 49.63 / SGOV 33.89 / growth 5.56) define over- and underweight. Phase 3's `plan_transfer`
  SGOV-first sale list stays in the notes for reference only. Every trade in a T5 run has the exact
  text "Claire-approved deviation from PRD §T5" in its reason.
  - **`proportional_overweight` (default; Claire-approved deviation from PRD §T5, Nov 29, 2026):**
    - **What's sold:** the cash still needed (transfer − cash on hand) comes from every holding that is
      overweight against the post-transfer targets. Each sale is sized in proportion to that
      holding's dollar overweight. The overweights always add up to at least the cash needed, so before
      rounding no holding is sold below target.
    - **Rows:** `trade_kind = t5_funding`, labelled "Sell X (T5 funding)", driver `T5`.
    - **Whole shares:** the sale is floored, then topped up one share at a time until the sales cover
      the need. Top-ups go first to holdings that stay at or above target, then to the largest
      remainder. The plan never overspends, and the overshoot is under one share.
    - **Minimum:** a sale under $100 (before or after rounding) is dropped, smallest first. Its dollars
      are re-spread over the others when their overweight still covers the need. Otherwise the sale is
      kept and listed as forced (`forced_small`).
    - **No buys:** underweight holdings aren't bought in the transfer run. The transfer only needs
      cash and the overweights always cover it, so a buy is never required. Underweights wait for the
      next rebalance run. The Jan 2033 run is also a quarter-end run, so the growth sleeve's top-up
      waits a quarter.
    - **Residual cash and sweep:** what the sales raise over the transfer stays as cash, but any whole
      SGOV shares it could buy are netted into an SGOV sale. The row becomes `t5_funding+sweep`, and
      fewer SGOV are sold, never fewer than the $100 minimum. The sweep never buys in this run.
    - **Fixture result:** sell 398 QUAL $21,758.66, 169 SGOV $17,019.99 and 18 SPMO $2,232.00.
      Residual cash is $60.65, under one SGOV share, so no sweep. ANET (≈$85 share), NWSA, FIG and
      SCHL are overweight by a few dollars each, so they're dropped under the minimum and re-spread.
      The growth sleeve is underweight and isn't touched.
  - **`sgov_first`:** SGOV first, then the most overweight holding, then pro-rata across what is left,
    the same order as Phase 3's `plan_transfer`. It is applied to today's holdings, after cash on hand.
    The same rounding, minimum, no-buy and sweep rules apply, except top-ups don't try to keep SGOV at
    target. Fixture: sell 407 SGOV, $40,988.97, residual $38.97.
  - **`full_rebalance`:** the earlier Phase 4 behavior. Every line is traded to its post-transfer
    target, and it would buy underweight lines where rounding and the minimum allow. In the fixture it
    sells QUAL ≈ $22.0k, SGOV $16.5k (net: the rebalance would sell 170 and the $678.77 left over keeps
    6), SPMO $2.4k and one ANET, and makes no buys: the sleeve's buys round to zero or fall under
    $100. Reasons end with "T5 transfer run, full_rebalance setting …".
- "No signal, no trade": trades only at a quarterly run or when a trigger changes state
  (`fired`/`released`), or as `rebalance_due` says. An `active` hold alone off-quarter makes no trades.
- Sells are listed first, then buys, biggest first (a sweep-only row last). `--min-trade` skips small
  trades and trims buys if cash runs short.
- Reasons split target − current into each trigger adjustment, the T6 glide position, the T5 transfer,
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
`run_id`, `trade_kind` (`rebalance`, `rebalance+sweep`, `sweep`, or in the January 2033 transfer run
`t5_funding` / `t5_funding+sweep`, as above), `t6_glide_fraction`). Fractions are decimals; `t1_sp500_dd` is a positive drawdown; `t4_relpb_d12`
is a log change; `t2_mv_tilt` is a fraction; `t6_step` is the calendar quarter label like `2 of 10`; `t6_glide_fraction` is Phase 3's
`glide_step.fraction` (e.g. 0.074074 = 2/27, blank if not given or T6 not started); `triggers_fired` lists the
triggers in effect (fired or active), `;`-joined in PRD priority order, so released triggers are
excluded. The file is rebuilt from the JSONL log on each export, so approval columns show the latest
approval events. The schema asks for nothing else in DIR. Regenerate it from
`checker/` with `python -m recommend --log recommend/examples/sample_decision_log.jsonl export-phase6`.

The current file in `phase4-export/` was built from the 8 fixture runs
(`examples/sample_decision_log.jsonl`, all pending). It's sample data, not live checker runs.

## Historical replay (simulation), 1996-01 to 2026-09
One command rebuilds the whole replay (about 5 s):
```
cd /workspace/wharton/checker && /workspace/venv/bin/python -m recommend replay --overwrite
python -m recommend export-replay [--phase6-dir DIR]   # rebuild the CSVs from the replay log only
```
`--start/--end YYYY-MM` change the window. `--no-compare` skips the research comparison. Without
`--overwrite` it refuses to touch an existing replay log. The replay is deterministic: the same code
and data give the same rows, and only `recorded_at` and the hashes differ.

- **Pipeline:** every month, Phase 1 data goes through `trigger_engine.evaluate`, with the engine
  state carried from month to month as in live use. A Phase 4 run is logged at every quarter-end and
  in every other month where a trigger fires or releases. For each logged run, Phase 3
  (`optimize.states_from_engine`, `build_targets`, `to_phase4_targets`) feeds `build_trade_plan`
  with the same settings as live: whole shares, $100 minimum and the netted SGOV sweep. The trades
  are applied in full at that month-end level and the holdings carry forward. Months with neither a
  quarter-end nor a state change trade nothing and just drift with prices.
- **Start:** notional $150,000 at IPS weights at the end of 1995-12, in whole shares, the same rule
  as Phase 1's MODEL 150k file. Dividends are inside the total-return levels. There are no trading
  costs.
- **Data** (`history.py` docstring has the details; nothing is invented):
  - T1: Phase 1 `store/signals_monthly.csv`, read with `trigger_engine.phase1.inputs_for_month`.
  - T4: French relative P/B columns, the official source; never the nowcast.
  - T2: Phase 1 SPMO/SPY returns from 2015-11. Before that, the research spliced proxy
    (`backtest/data.py`: MOM = French BIG HiPRIOR, MKT = SPY).
  - Prices: Phase 1 `snapshots/latest/monthly.csv` adj_close where a ticker trades. Before that,
    each ticker is back-extended with the research spliced returns: SPMO from MOM, QUAL from French
    BIG HiOP, SGOV from French RF then BIL, and growth names from French BusEq then QQQ.
  - **T3 is skipped in every month:** there is no point-in-time fundamentals history. The engine
    says "not scheduled" when given no fundamentals; the replay records it as `skipped` with that
    reason.
  - T5 (January 2029–2033) and T6 (from Q4 2030) are "not scheduled" throughout.
  - Each row's `replay` block, and the CSV `data_notes` column, lists the proxies and skips for
    that month.
- **Kept apart from live:**
  - The log is `recommend/replay/decision_log_replay_1996_2026.jsonl`, append-only and hash-chained
    like the live log.
  - Every row has `mode = "replay"`, and a log holds one mode only: a live log refuses replay rows
    and vice versa.
  - Each replay run gets an automatic approval event: `approval_status = "replay-auto"`,
    `approved_by = "replay (simulation)"`, and `approved_at` = the simulated run date.
  - **`executed` stays `False` for every replay row.** `mark_executed` refuses replay runs, and
    `approve` refuses human approvals in a replay log.
  - The live gate is unchanged. A live log still rejects system or auto approvers, and also rejects
    "replay (simulation)", "replay", "simulation" and "backtest" as approvers, plus the
    `replay-auto` status. `replay_approve` is refused in a live log.
- **Outputs:**
  - `recommend/phase4-export/decision_log_replay_1996_2026.csv`: the Phase 6 schema columns, then
    `mode` and `data_notes`.
  - `recommend/phase4-replay/decision_log.csv`: the same rows under the file name
    `generate_report.py --phase4 DIR` reads. Use `--phase4 recommend/phase4-replay` for a report
    built on the replay.
  - The sample `recommend/phase4-export/decision_log.csv` is never written by the replay; exporting
    replay rows to that path is refused.
  - `recommend/replay/replay_vs_research.md`: a comparison with the research engine
    (`backtest/engine.py`, `configs.opt()`, read-only; no bytecode is written under backtest/).
    It covers max drawdown, episode drawdowns, SGOV peaks, trigger on/off months, and the Phase 3
    targets of every logged run against the research targets.

## Files
`config.py` + `recommend.toml` settings · `history.py` historical replay · `contract.py` input contract, dates and guardrails · `trades.py` trade list · `t5_funding.py` January 2033 transfer funding · `reasons.py` reason and
not-fired text · `report.py` Markdown and Section 7 text · `decision_log.py` log, gate and CSV ·
`adapters.py` Phase 1/2/3 glue · `pipeline.py` one-call run · `__main__.py` CLI ·
`tests/` pytest, with `tests/fixtures/make_fixtures.py` to regenerate the JSON fixtures ·
`examples/` sample reports.
