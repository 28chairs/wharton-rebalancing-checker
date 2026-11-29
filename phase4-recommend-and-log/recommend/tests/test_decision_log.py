import csv
import json
import re

import pytest

from recommend.decision_log import ApprovalError, LogIntegrityError
from recommend.trades import build_trade_plan


def record(log, load, name="quarterly_t6_t2"):
    run = load(name)
    return log.record_run(run, build_trade_plan(run))


def test_record_has_prd_log_fields(log, load):
    rid = record(log, load)
    e = log.recommendation(rid)
    for k in ("run_date", "data_timestamp", "triggers", "trades", "approval", "executed"):
        assert k in e
    assert {t["id"]: t["status"] for t in e["triggers"]}["T2"] == "fired"
    assert e["triggers"][0]["observed"]["t1_sp500_dd"] == 0.041
    assert e["asof_date"] == "2030-12-31" and e["run_date"] == "2031-01-02"
    assert e["settings"] == {"min_trade_usd": 100.0, "sweep_to": "SGOV", "fractional": False}
    assert all(t["reason"] for t in e["trades"])
    assert e["approval"]["status"] == "pending" and e["executed"] is False


def test_append_only_existing_lines_never_rewritten(log, load):
    rid = record(log, load)
    before = log.path.read_bytes()
    log.approve(rid, "Laura Gao", note="looks right")
    log.mark_executed(rid, "Claire Huang")
    after = log.path.read_bytes()
    assert after.startswith(before)                     # old bytes untouched
    events = [json.loads(l)["event"] for l in after.decode().splitlines()]
    assert events == ["recommendation", "approval", "execution"]
    assert log.verify() == 3


def test_tampering_is_detected_and_blocks_appends(log, load):
    rid = record(log, load)
    log.approve(rid, "Laura Gao")
    lines = log.path.read_text().splitlines()
    first = json.loads(lines[0])
    first["section_b_value"] = 1.0
    lines[0] = json.dumps(first)
    log.path.write_text("\n".join(lines) + "\n")
    with pytest.raises(LogIntegrityError):
        log.verify()
    with pytest.raises(LogIntegrityError):
        log.mark_executed(rid, "Claire Huang")


def test_deleted_line_detected(log, load):
    rid = record(log, load)
    log.approve(rid, "Laura Gao")
    lines = log.path.read_text().splitlines()
    log.path.write_text(lines[1] + "\n")
    with pytest.raises(LogIntegrityError):
        log.verify()


# --- approval gate: nothing executed without human sign-off ------------------

def test_cannot_execute_without_approval(log, load):
    rid = record(log, load)
    with pytest.raises(ApprovalError, match="no human approval"):
        log.mark_executed(rid, "Claire Huang")
    assert log.status(rid).executed is False
    assert [json.loads(l)["event"] for l in log.path.read_text().splitlines()] == ["recommendation"]


def test_cannot_execute_after_rejection(log, load):
    rid = record(log, load)
    log.approve(rid, "Laura Gao", decision="rejected", note="wait for month-end")
    with pytest.raises(ApprovalError):
        log.mark_executed(rid, "Claire Huang")


@pytest.mark.parametrize("who", ["", "  ", "checker", "system", "Auto", "bot", "Grok Bot"])
def test_system_actors_cannot_approve(log, load, who):
    rid = record(log, load)
    with pytest.raises(ApprovalError, match="named person"):
        log.approve(rid, who)
    with pytest.raises(ApprovalError):
        log.mark_executed(rid, "Claire Huang")


def test_executor_must_be_a_person(log, load):
    rid = record(log, load)
    log.approve(rid, "Laura Gao")
    with pytest.raises(ApprovalError, match="named person"):
        log.mark_executed(rid, "checker")


def test_approved_then_executed(log, load):
    rid = record(log, load)
    log.approve(rid, "Laura Gao")
    ev = log.mark_executed(rid, "Claire Huang", note="placed in competition platform")
    st = log.status(rid)
    assert st.executed and st.approver == "Laura Gao" and st.executed_by == "Claire Huang"
    assert ev["approved_by"] == "Laura Gao"
    with pytest.raises(ApprovalError, match="already marked executed"):
        log.mark_executed(rid, "Claire Huang")
    with pytest.raises(ApprovalError, match="already executed"):
        log.approve(rid, "Laura Gao", decision="rejected")


def test_t3_needs_one_time_item_confirmation(log, load):
    rid = record(log, load, "quarterly_t3")
    with pytest.raises(ApprovalError, match="Trigger 3"):
        log.approve(rid, "Laura Gao")
    log.approve(rid, "Laura Gao", t3_confirmed=True, note="NWSA/SHOP drops are operating, not one-time")
    assert log.status(rid).t3_confirmed


def test_no_trade_run_cannot_be_executed(log, load):
    rid = record(log, load, "monthly_no_signal")
    log.approve(rid, "Laura Gao")
    with pytest.raises(ApprovalError, match="no trades"):
        log.mark_executed(rid, "Claire Huang")


def test_duplicate_run_refused(log, load):
    record(log, load)
    with pytest.raises(ValueError, match="already logged"):
        record(log, load)


def test_unknown_run(log):
    with pytest.raises(KeyError):
        log.approve("2031-01-02-deadbeef", "Laura Gao")


# --- CSV export --------------------------------------------------------------

def test_csv_exports(log, load, tmp_path):
    a = record(log, load, "quarterly_t6_t2")
    b = record(log, load, "quarterly_no_signal")
    log.approve(a, "Laura Gao")
    log.mark_executed(a, "Claire Huang")

    runs = list(csv.DictReader(open(log.export_csv(tmp_path / "runs.csv", "runs"))))
    assert [r["run_id"] for r in runs] == [a, b]
    ra, rb = runs
    assert ra["approval_status"] == "approved" and ra["approver"] == "Laura Gao" and ra["executed"] == "True"
    assert rb["approval_status"] == "pending" and rb["executed"] == "False"
    assert ra["T2_status"] == "fired" and json.loads(ra["T1_values"])["t1_sp500_dd"] == 0.041
    assert re.search(r"SELL \d+ SPMO", ra["trades"]) and "T2:" in ra["reasons"]

    trades = list(csv.DictReader(open(log.export_csv(tmp_path / "trades.csv", "trades"))))
    assert {t["run_id"] for t in trades} == {a, b}
    assert all(t["reason"] for t in trades)

    events = list(csv.DictReader(open(log.export_csv(tmp_path / "events.csv", "events"))))
    assert [e["event"] for e in events] == ["recommendation", "recommendation", "approval", "execution"]
