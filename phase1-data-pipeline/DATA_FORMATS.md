# Rebalancing checker — Phase 1 data formats (v1)

Status: **published early for Phase 2**. Kept in sync with the code in `checker/`
(`checker/schema.py` is the machine-readable source of truth for column lists;
`tests/test_formats.py` checks every snapshot file against it).

## Where things live

```
/workspace/wharton/checker/
  checker/                 Python package (run: cd /workspace/wharton/checker && /workspace/venv/bin/python -m checker.pipeline)
  store/raw/               raw cached pulls (yfinance CSV/JSON, Kenneth French zips), one file per pull, never edited
  snapshots/<RUN_DATE>/    one snapshot per run (RUN_DATE = YYYY-MM-DD, America/Los_Angeles)
  snapshots/latest/        copy of the most recent snapshot (same files)
  examples/holdings_example.csv
```

Snapshot files (all CSV are UTF-8, comma separated, header row, `.` decimal, empty cell = missing / NaN):

| File | Grain | Used by |
|---|---|---|
| `manifest.json` | one per run | all (timestamps, sources, per-trigger data readiness) |
| `prices_daily.csv` | one row per (date, ticker) | baseline, T1, T2 |
| `monthly.csv` | one row per (month, ticker) | T1, T2 |
| `fundamentals.csv` | one row per (ticker, freq, period_end) | T3 |
| `t3_inputs.csv` | one row per (ticker, basis) | T3 |
| `tech_pb.csv` | one row per month | T4 |
| `holdings.csv` | one row per holding line | baseline, T5 |
| `warnings.json` | list of warning objects | all |
| `latest.json` | small summary of the newest values | humans / quick checks |

## Conventions

- **Dates** are ISO `YYYY-MM-DD` (exchange trading date, no time zone). **Months** are `YYYY-MM`.
- **Prices** are USD per share (index points for `^GSPC`).
- **Returns, distances, changes and weights are decimals** (`-0.10` = −10%), never percents.
  The only exception is `roe_change_pts`, which is in percentage points (ROE 30% → 27% = `-3.0`).
- **Tickers** use Yahoo symbols: `SPMO QUAL SGOV MSFT AVGO TSM ANET ADBE NWSA ADSK SHOP FIG SCHL DUOL ^GSPC SPY`.
- Missing values are **never filled**: no forward-fill across gaps, no interpolation, no guessed numbers.
  A missing value is an empty cell plus (where relevant) a warning.
- Sort order: by the key columns listed for each file, ascending.

## `prices_daily.csv`

Key: (`date`, `ticker`). Full available history per ticker (^GSPC from 1927).

| column | dtype | unit / meaning |
|---|---|---|
| date | date | trading date |
| ticker | str | Yahoo symbol |
| close | float | raw close (split-adjusted by Yahoo, not dividend-adjusted). Use for **index levels / 52-week high / 10-month MA**. |
| adj_close | float | dividend+split adjusted close. Use for **total returns** (T2). For `^GSPC`, equal to `close`. |
| volume | float | shares (0 / empty for the index) |
| source | str | `yfinance` (live), `yfinance-cache` (earlier pull from `store/raw/`), or `research-file` (`/workspace/wharton/data/yf_close.csv`, adj close only) |

```
date,ticker,close,adj_close,volume,source
2026-11-27,^GSPC,7297.490234,7297.490234,0,yfinance
```

## `monthly.csv`

Key: (`month`, `ticker`). One row per calendar month in which the ticker has at least one daily close.

| column | dtype | meaning |
|---|---|---|
| month | str `YYYY-MM` | calendar month |
| ticker | str | |
| asof_date | date | last trading date in that month with data |
| month_complete | bool | `True` if the calendar month ended before the run date. The current month is `False` (its "month-end" is just the latest close). **Triggers must only act on complete months.** |
| close | float | raw close on `asof_date` |
| adj_close | float | adjusted close on `asof_date` |
| ret_m | float | monthly total return = adj_close / previous month's adj_close − 1 (empty for the first month, which is partial) |
| high_52w | float | max raw daily close over the trailing 252 trading days ending on `asof_date` (inclusive); empty if fewer than 200 days of history |
| dist_52w_high | float | close / high_52w − 1 (≤ 0; −0.10 = 10% below the high) |
| sma10 | float | mean of the last 10 month-end raw closes, including this month; empty if fewer than 10 months |
| above_sma10 | bool | close > sma10 (empty if sma10 empty) |

T1 reads `ticker == "^GSPC"`; T2 compares `ret_m` of `SPMO` vs `SPY` (SPY adj = S&P 500 total-return proxy, as in the research backtest).

## `fundamentals.csv`

Key: (`ticker`, `freq`, `period_end`). Source: yfinance statements (Yahoo), the same source the research `t3snap*.py` used.

| column | dtype | meaning |
|---|---|---|
| ticker | str | sleeve name |
| freq | str | `Q` (quarterly statement) or `A` (annual / fiscal year) |
| period_end | date | fiscal period end |
| diluted_eps | float | USD per share (reporting currency for foreign filers — see note) |
| net_income | float | reporting currency |
| ebitda | float | reporting currency (Yahoo "EBITDA") |
| total_debt | float | reporting currency (balance sheet, at period end) |
| stockholders_equity | float | reporting currency (balance sheet, at period end) |
| currency | str | Yahoo `financialCurrency` (e.g. TSM = `TWD`) |
| fetched_at | datetime | UTC ISO timestamp of the pull |

Ratios are currency-neutral, so mixing currencies across tickers is fine; never compare raw amounts across tickers.

## `t3_inputs.csv`

Key: (`ticker`, `basis`). The "latest vs a year earlier" figures T3 needs. **No pass/fail here** — thresholds belong to Phase 2.

| column | dtype | meaning |
|---|---|---|
| ticker | str | |
| basis | str | `quarterly_yoy`: latest quarter vs the same quarter one year earlier (4 quarters back), flows annualized ×4 for ROE and Debt/EBITDA. `annual`: latest fiscal year vs prior fiscal year (what `backtest/t3snap2.py` used). |
| period_end / prior_period_end | date | the two periods compared |
| eps / eps_prior | float | diluted EPS |
| eps_change | float | eps / eps_prior − 1; **empty if eps_prior ≤ 0** (percent change undefined) |
| roe / roe_prior | float | net income (annualized for `quarterly_yoy`) / stockholders equity at period end, decimal |
| roe_change_pts | float | (roe − roe_prior) × 100, percentage points |
| debt_ebitda / debt_ebitda_prior | float | total debt / EBITDA (annualized for `quarterly_yoy`); **empty if EBITDA ≤ 0** |
| debt_ebitda_change | float | debt_ebitda − debt_ebitda_prior (×, turns) |
| complete | bool | all three changes are non-empty |

## `tech_pb.csv`  (Trigger 4 — PROXY, see below)

Key: `month`. Tech (French 12-industry **BusEq**) price-to-book relative to the whole market.

| column | dtype | meaning |
|---|---|---|
| month | str `YYYY-MM` | |
| rel_pb_log | float | log( P/B_tech / P/B_market ) |
| rel_pb | float | exp(rel_pb_log) — the relative multiple itself |
| z_10y | float | (rel_pb_log − rolling 120-month mean) / rolling 120-month std (min 60 months), sample std |
| chg_12m_log | float | rel_pb_log − rel_pb_log 12 months earlier (T4 "> 25%" ⇔ `chg_12m > 0.25` ⇔ `chg_12m_log > log(1.25)=0.2231`) |
| chg_12m | float | exp(chg_12m_log) − 1 |
| source | str | `french` (Ken French data, official method) or `nowcast_xlk_spy` (months after the last French month; see below) |
| is_proxy | bool | always `True` — this is a book-value proxy, not a true monthly P/B |

**Method (= research backtest `backtest/data.py::signals`, the PRD definition):** French annual "Sum of BE / Sum of ME" for
year *y* (book equity of fiscal year *y−1* over market equity in Dec *y−1*) gives P/B_tech = 1/BE/ME(BusEq) and
P/B_market = ΣME/ΣBE across the 12 industries (ME = number of firms × average firm size, Dec *y−1*). That anchor is
used from July of year *y*, then moved each month by the cumulative log relative price return of BusEq vs the market
since January *y*. **Proxy caveats:** annual book value only (no quarterly updates), BE/ME published to 2 decimals,
and French data lags ~1–2 months.
**Nowcast rows** extend the series past the last French month by applying the XLK vs SPY monthly total-return ratio
to the last French value. They are flagged `source=nowcast_xlk_spy` and carry a `PROXY` warning; Phase 2 may choose to
ignore them (recommended default: act only on `source == "french"`).

## Holdings input (`examples/holdings_example.csv` → snapshot `holdings.csv`)

Input CSV columns (header required; extra columns are rejected):

| column | dtype | required | rule |
|---|---|---|---|
| as_of | date | yes | the same value on every row |
| section | str | yes | `B` or `A` |
| ticker | str | yes | Section B: one of the 15 Section B tickers or `CASH`. Section A: exactly one row with ticker `SECTION_A_TOTAL` |
| shares | float | one of shares / market_value_usd | ≥ 0. Not allowed for `CASH` / `SECTION_A_TOTAL` |
| market_value_usd | float | one of shares / market_value_usd | ≥ 0 |

Validation errors (bad header, bad section/ticker, duplicate ticker, negative numbers, both value fields empty, mixed `as_of`)
raise `HoldingsError`. If only `shares` is given, value = shares × latest `close` from the snapshot; the price date is recorded.
If both are given and they disagree by > 1%, a `HOLDINGS_MISMATCH` warning is raised (market value kept).

Snapshot `holdings.csv` (normalized) columns:
`as_of` (date), `section` (str), `ticker` (str), `shares` (float), `price` (float), `price_date` (date),
`market_value_usd` (float), `value_source` (`input` | `shares_x_close`), `weight_in_section` (decimal; Section B rows sum to 1; Section A row = 1).

The example file is a **template**: it is the PRD Section 2 target allocation on \$150,000 (dollar amounts from the PRD)
plus Section A = \$300,000 (the 2027 deposit in the IPS). It is not real holdings.

## `warnings.json`

A JSON list. Each warning:

| field | type | meaning |
|---|---|---|
| code | str | `FETCH_FAILED`, `FALLBACK_SOURCE`, `MISSING_TICKER`, `STALE`, `GAP`, `NAN`, `INSUFFICIENT_HISTORY`, `FUNDAMENTALS_MISSING`, `PROXY`, `HOLDINGS_MISMATCH`, `HOLDINGS_PRICE_STALE` |
| severity | str | `error` (input unusable → skip dependent triggers), `warn` (usable, but look), `info` |
| dataset | str | `prices`, `monthly`, `fundamentals`, `tech_pb`, `holdings` |
| ticker | str or null | |
| triggers | list[str] | triggers affected, e.g. `["T1","T2"]` |
| message | str | human-readable |
| last_date | str or null | last observation date/month seen |
| detail | object | code-specific numbers (e.g. `{"age_business_days": 4, "threshold": 2}`) |

```json
{"code": "STALE", "severity": "error", "dataset": "prices", "ticker": "SGOV", "triggers": ["baseline"],
 "message": "SGOV last close 2026-11-20 is 5 business days old (threshold 2)", "last_date": "2026-11-20",
 "detail": {"age_business_days": 5, "threshold": 2}}
```

Thresholds (in `checker/config.py`): daily prices stale if > 2 business days old; gap if > 5 calendar days between
consecutive closes (checked over the last 2 years); NaN check over the last 252 trading days; fundamentals stale if the
latest quarter ended > 200 days before the run; tech P/B (French) stale if its last month is > 2 months before the
last complete month.

## `manifest.json`

```json
{"run_date": "2026-11-29", "run_ts_utc": "...", "pipeline_version": "1.0",
 "datasets": {"prices": {"last_date": "2026-11-27", "source": "yfinance", "rows": 0}, "...": {}},
 "trigger_data_ready": {"baseline": true, "T1": true, "T2": true, "T3": true, "T4": true, "T5": true, "T6": true},
 "warning_counts": {"error": 0, "warn": 0, "info": 0}, "files": ["prices_daily.csv", "..."]}
```

`trigger_data_ready[T]` is `false` if any `error` warning lists `T`. Per PRD §6 the engine then skips `T` and logs why.
T6 needs only the calendar, so it is always ready.
