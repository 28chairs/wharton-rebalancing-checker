import csv
import datetime as dt
import json
from pathlib import Path

import pytest

from trigger_engine import evaluate
from trigger_engine.phase1 import inputs_for_month, inputs_from_store, load_signals_monthly, load_t3_inputs

ROOT = Path(__file__).resolve().parent.parent
COLS = ["month", "asof_date", "month_complete", "t1_sp500_close", "sp500_52w_high", "t1_sp500_dd", "t1_sma10",
        "sp500_above_sma10", "spmo_return", "sp500_return", "t2_spmo_minus_spx_month", "rel_pb", "rel_pb_12m_ago",
        "t4_relpb_z", "t4_relpb_d12", "t4_relpb_z_d12", "t4_relpb_z_nowcast", "t4_relpb_d12_nowcast"]


def write(tmp_path, rows):
    p = tmp_path / "signals_monthly.csv"
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    return p


def row(month, complete=True, **kw):
    base = dict(month=month, asof_date=f"{month}-28", month_complete=str(complete), t1_sp500_close="95",
                sp500_52w_high="100", t1_sp500_dd="0.05", t1_sma10="90", spmo_return="0.01", sp500_return="0.01")
    base.update({k: str(v) for k, v in kw.items()})
    return base


def test_positive_dd_and_renamed_fields(tmp_path, cfg):
    p = write(tmp_path, [row("2029-01"), row("2029-02"),
                         row("2029-03", t1_sp500_close="90", t1_sp500_dd="0.10", t1_sma10="95")])
    i = inputs_for_month("2029-03", load_signals_monthly(p))
    assert i.as_of == dt.date(2029, 3, 31) and i.market.t1_sma10 == 95.0 and i.market.t1_sp500_dd == 0.10
    r = evaluate(i, None, cfg)
    assert r.signals["T1"].status == "fired"            # 0.10 positive = 10% below the high, inclusive


def test_t4_latest_french_month_and_staleness(tmp_path, cfg):
    p = write(tmp_path, [row("2029-01"), row("2029-02"), row("2029-03", t4_relpb_z="2.4", t4_relpb_d12="0.2232"),
                         row("2029-04", t4_relpb_z_nowcast="0.1", t4_relpb_d12_nowcast="-0.9"),
                         row("2029-05"), row("2029-06")])
    rows = load_signals_monthly(p)
    assert evaluate(inputs_for_month("2029-03", rows), None, cfg).signals["T4"].status == "fired"
    # April and May reuse the March French reading (1 and 2 months behind); nowcast columns are ignored
    i = inputs_for_month("2029-04", rows)
    assert i.tech.asof_date == dt.date(2029, 3, 31) and i.tech.t4_relpb_z == 2.4
    assert evaluate(i, None, cfg).signals["T4"].status == "fired"
    assert evaluate(inputs_for_month("2029-05", rows), None, cfg).signals["T4"].status == "fired"
    # June: 3 months behind -> stale -> skipped
    r = evaluate(inputs_for_month("2029-06", rows), None, cfg)
    assert r.signals["T4"].status == "skipped" and "3 months behind" in r.signals["T4"].reason


def test_t2_window_from_rows(tmp_path, cfg):
    p = write(tmp_path, [row("2029-01", spmo_return="0.00"), row("2029-02", spmo_return="0.00"),
                         row("2029-03", spmo_return="0.00")])
    r = evaluate(inputs_for_month("2029-03", load_signals_monthly(p)), None, cfg)
    assert r.signals["T2"].status == "fired"            # 3 x -1.0% = -3.0%


def test_incomplete_row_fires_nothing(tmp_path, cfg):
    p = write(tmp_path, [row("2029-01"), row("2029-02"),
                         row("2029-03", complete=False, t1_sp500_dd="0.30", t1_sp500_close="70")])
    i = inputs_for_month("2029-03", load_signals_monthly(p))
    assert i.month_complete is False
    r = evaluate(i, None, cfg)
    assert r.fired == [] and r.signals["T1"].status == "skipped"


@pytest.mark.skipif(not (ROOT / "store" / "signals_latest.json").exists(), reason="Phase 1 store not built")
def test_real_store_latest_complete_month(cfg):
    t3 = ROOT / "snapshots" / "latest" / "t3_inputs.csv"
    i = inputs_from_store(ROOT / "store", t3 if t3.exists() else None)
    latest = json.loads((ROOT / "store" / "signals_latest.json").read_text())["latest_complete_month"]
    assert i.month_complete and i.as_of.strftime("%Y-%m") == latest["month"]
    r = evaluate(i, None, cfg)
    assert set(r.signals) == {"T1", "T2", "T3", "T4", "T5", "T6"}
    if t3.exists():
        annual, quarterly = load_t3_inputs(t3)
        assert all(f.basis == "annual" for f in annual.values())
        assert quarterly and all(f.basis.startswith("quarterly") for f in quarterly.values())


def test_t3_inputs_filing_date_read(tmp_path, cfg):
    p = tmp_path / "t3_inputs.csv"
    p.write_text("ticker,basis,official,period_end,prior_period_end,eps,eps_prior,roe,roe_prior,debt_ebitda,"
                 "debt_ebitda_prior,filing_date,filing_form\n"
                 "NWSA,annual,True,2028-06-30,2027-06-30,1.0,2.0,0.05,0.12,1.8,2.1,2028-08-10,10-K\n"
                 "SHOP,annual,True,2027-12-31,2026-12-31,0.5,1.0,0.05,0.12,0.1,0.8,,\n"
                 "NWSA,quarterly_yoy_early_warning,False,2028-12-31,2027-12-31,0.2,0.5,0.05,0.12,1.8,2.1,2029-02-05,10-Q\n")
    annual, quarterly = load_t3_inputs(p)
    assert annual["NWSA"].filing_date == dt.date(2028, 8, 10) and annual["NWSA"].filing_form == "10-K"
    assert annual["SHOP"].filing_date is None and quarterly["NWSA"].filing_form == "10-Q"
    from trigger_engine.rules import evaluate_t3
    from trigger_engine.state import T3State
    o = evaluate_t3(annual, {}, T3State(), cfg, dt.date(2029, 2, 28), quarterly=quarterly)
    assert "NWSA" in o.state.cuts                                  # filed 202 days ago: fresh
    assert o.result.values["filing_date_fallback"][0].startswith("SHOP: filing_date missing")
    assert "SHOP" in o.state.cuts                                  # period end 425 days ago: fresh
