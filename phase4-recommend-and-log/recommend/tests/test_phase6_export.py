"""decision_log.csv for Phase 6 (report/INPUT_SCHEMA.md, 'Phase 4 (Jimmy): --phase4 DIR')."""
import csv
import re

from recommend.__main__ import main
from recommend.decision_log import PHASE6_COLUMNS, export_phase6
from recommend.trades import build_trade_plan
from .conftest import FIXTURES

HEADER = ("run_date,data_timestamp,triggers_fired,reason,approval_status,approved_by,approved_at,executed,"
          "section_b_value,trade_ticker,trade_side,from_weight,to_weight,amount_usd,shares,"
          "t1_sp500_dd,t1_sp500_close,t1_sma10,t1_state,t2_streak_months,t2_cum_shortfall,t2_state,t2_mv_tilt,"
          "t3_fails,t4_relpb_z,t4_relpb_d12,t4_state,t5_funding_ratio,t5_projected_gap,t6_step,"
          "not_fired_summary,asof_date,run_id,trade_kind,t6_glide_fraction")


def _rec(log, load, name):
    run = load(name)
    return log.record_run(run, build_trade_plan(run))


def test_header_and_formats(log, load, tmp_path):
    a = _rec(log, load, "quarterly_t6_t2")
    b = _rec(log, load, "monthly_no_signal")
    c = _rec(log, load, "quarterly_t3")
    log.approve(a, "Laura Gao")
    log.approve(c, "Laura Gao", decision="rejected", note="check SHOP filing first")
    out = export_phase6(log, tmp_path / "phase4")
    assert out.name == "decision_log.csv" and out.parent.name == "phase4"
    text = out.read_text(encoding="utf-8")
    assert text.splitlines()[0] == HEADER
    assert HEADER.split(",")[:5] == ["run_date", "data_timestamp", "triggers_fired", "reason", "approval_status"]
    assert HEADER.split(",") == PHASE6_COLUMNS
    rows = list(csv.DictReader(text.splitlines()))
    ra = [r for r in rows if r["run_id"] == a]
    rb = [r for r in rows if r["run_id"] == b]
    rc = [r for r in rows if r["run_id"] == c]
    # one row per trade; a no-trade run = one row with blank trade fields
    assert len(ra) == len(log.recommendation(a)["trades"]) and len(rb) == 1
    assert rb[0]["trade_ticker"] == "" and rb[0]["amount_usd"] == "" and rb[0]["reason"].startswith("No signal")
    for r in rows:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["run_date"])
        assert r["approval_status"] in ("pending", "approved", "rejected")
        assert r["triggers_fired"] == "" or re.fullmatch(r"T[1-6](;T[1-6])*", r["triggers_fired"])
        assert r["reason"]
    assert {r["approval_status"] for r in ra} == {"approved"} and ra[0]["approved_by"] == "Laura Gao"
    assert {r["approval_status"] for r in rb} == {"pending"}
    assert {r["approval_status"] for r in rc} == {"rejected"}
    r0 = ra[0]
    assert r0["run_date"] == "2031-01-02" and r0["asof_date"] == "2030-12-31"
    assert r0["triggers_fired"] == "T6;T2"
    assert r0["t1_sp500_dd"] == "0.041" and r0["t1_state"] == "normal"       # positive decimal drawdown
    assert r0["t2_streak_months"] == "3" and r0["t2_cum_shortfall"] == "-0.018"
    assert r0["t2_mv_tilt"] == "0.0701"                                        # fraction, not pp
    assert r0["t4_relpb_d12"] == "0.058269"                                    # LOG change = ln(1.06)
    assert r0["t6_step"] == "2 of 10"                                          # calendar label
    assert r0["t6_glide_fraction"] == "0.074074"                               # 2/27 actually applied
    assert r0["not_fired_summary"].startswith("Not fired: T1 (")
    for r in ra:
        assert 0 <= float(r["from_weight"]) <= 1 and 0 <= float(r["to_weight"]) <= 1   # fractions
        assert r["trade_side"] in ("BUY", "SELL") and float(r["amount_usd"]) > 0
    assert {r["trade_kind"] for r in ra} <= {"rebalance", "sweep", "rebalance+sweep"}
    assert any(r["trade_kind"] == "rebalance+sweep" for r in ra)
    assert rc[0]["t3_fails"] == "NWSA:2;SHOP:2"
    assert rb[0]["executed"] == "False"


def test_cli_export_phase6(tmp_path, capsys):
    log = str(tmp_path / "log.jsonl")
    assert main(["--log", log, "run", "--input", str(FIXTURES / "quarterly_t6_t2.json"),
                 "--reports", str(tmp_path / "r")]) == 0
    out_dir = tmp_path / "p4"
    assert main(["--log", log, "export-phase6", "--out-dir", str(out_dir)]) == 0
    assert (out_dir / "decision_log.csv").read_text().splitlines()[0] == HEADER
