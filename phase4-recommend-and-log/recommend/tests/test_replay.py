"""Historical replay mode: separate, append-only, hash-chained log; replay approvals never
reach the live human gate (and vice versa)."""
import csv
import json

import pytest

from recommend.decision_log import (MODE_REPLAY, PHASE6_COLUMNS, REPLAY_APPROVER, REPLAY_STATUS, ApprovalError,
                                    DecisionLog, LogIntegrityError, LogModeError, export_phase6)
from recommend.trades import build_trade_plan


def _replay_log(tmp_path, load, name="quarterly_t6_t2"):
    log = DecisionLog(tmp_path / "replay.jsonl", mode=MODE_REPLAY)
    run = load(name)
    rid = log.record_run(run, build_trade_plan(run), extra={"month": "2030-12", "skipped": {"T3": "gap"}})
    return log, rid


# -- live gate is unchanged ---------------------------------------------------------------------
@pytest.mark.parametrize("who", [REPLAY_APPROVER, "replay", "Replay (Simulation)", "simulation", "backtest",
                                 "auto", "checker", "bot"])
def test_live_log_rejects_system_and_replay_approvers(log, load, who):
    run = load("quarterly_t6_t2")
    rid = log.record_run(run, build_trade_plan(run))
    with pytest.raises(ApprovalError, match="named person"):
        log.approve(rid, who)
    with pytest.raises(ApprovalError, match="named person"):
        log.mark_executed(rid, who)
    assert log.status(rid).approval_status == "pending"


def test_live_log_rejects_replay_status_and_replay_approve(log, load):
    run = load("quarterly_t6_t2")
    rid = log.record_run(run, build_trade_plan(run))
    with pytest.raises(ApprovalError, match="replay"):
        log.approve(rid, "Laura Gao", decision=REPLAY_STATUS)
    with pytest.raises(ApprovalError, match="only allowed in a replay log"):
        log.replay_approve(rid)
    st = log.status(rid)
    assert st.approval_status == "pending" and not st.executed
    with pytest.raises(ApprovalError, match="no human approval"):
        log.mark_executed(rid, "Claire Huang")
    log.approve(rid, "Laura Gao")                                   # a person still works
    log.mark_executed(rid, "Claire Huang")
    assert log.status(rid).executed


def test_live_log_refuses_replay_rows(log, load):
    run = load("quarterly_t6_t2")
    log.record_run(run, build_trade_plan(run))
    run2 = load("quarterly_no_signal")
    with pytest.raises(LogModeError):
        log.record_run(run2, build_trade_plan(run2), mode=MODE_REPLAY)
    with pytest.raises(LogModeError):
        log.record_run(run2, build_trade_plan(run2), extra={"month": "x"})
    with pytest.raises(LogModeError):
        DecisionLog(log.path, mode=MODE_REPLAY)
    assert {e.get("mode") for e in log.entries()} == {"live"}


# -- replay log ---------------------------------------------------------------------------------
def test_replay_rows_are_auto_approved_never_executed(tmp_path, load):
    log, rid = _replay_log(tmp_path, load)
    assert log.mode == MODE_REPLAY and log.recommendation(rid)["mode"] == MODE_REPLAY
    log.replay_approve(rid)
    st = log.status(rid)
    assert st.approval_status == REPLAY_STATUS and st.approver == REPLAY_APPROVER and not st.executed
    with pytest.raises(ApprovalError):
        log.replay_approve(rid)                                     # once only
    with pytest.raises(ApprovalError, match="live runs only"):
        log.approve(rid, "Laura Gao")                               # no human approvals in a replay log
    with pytest.raises(ApprovalError, match="never executed"):
        log.mark_executed(rid, "Claire Huang")
    with pytest.raises(LogModeError):
        run = load("quarterly_no_signal")
        log.record_run(run, build_trade_plan(run), mode="live")     # no live rows in a replay log
    assert log.verify() == 2
    with pytest.raises(LogModeError):
        DecisionLog(log.path, mode="live")


def test_replay_export_schema_and_live_file_protected(tmp_path, load):
    log, rid = _replay_log(tmp_path, load)
    log.replay_approve(rid)
    out = export_phase6(log, tmp_path / "p6", "decision_log_replay_1996_2026.csv")
    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))
        header = rows and list(rows[0].keys())
    assert header == PHASE6_COLUMNS + ["mode", "data_notes"]
    assert all(r["mode"] == "replay" and r["approval_status"] == "replay-auto"
               and r["approved_by"] == "replay (simulation)" and r["executed"] == "False" for r in rows)
    assert "skipped: T3 (gap)" in rows[0]["data_notes"]
    # the live/sample file in recommend/phase4-export is never overwritten with replay rows
    from recommend.decision_log import _LIVE_PHASE6_DIR
    with pytest.raises(LogModeError):
        export_phase6(log, _LIVE_PHASE6_DIR)
    # a live log's export keeps the plain schema (no mode column)
    live = DecisionLog(tmp_path / "live.jsonl")
    run = load("quarterly_no_signal")
    live.record_run(run, build_trade_plan(run))
    p = export_phase6(live, tmp_path / "live")
    assert open(p).readline().strip().split(",") == PHASE6_COLUMNS


def test_cached_reader_still_detects_tampering(tmp_path, load):
    log, rid = _replay_log(tmp_path, load)
    log.replay_approve(rid)
    assert log.verify() == 2                                        # warms the cache
    lines = log.path.read_text().splitlines()
    e = json.loads(lines[0]); e["section_b_value"] = 1.0
    lines[0] = json.dumps(e, sort_keys=True, separators=(",", ":"))
    log.path.write_text("\n".join(lines) + "\n")
    with pytest.raises(LogIntegrityError):
        log.verify()


# -- the pipeline itself (short window, real Phase 1/2/3 code and data) -------------------------
@pytest.fixture(scope="module")
def short_replay(tmp_path_factory):
    from recommend.history import run_replay
    d = tmp_path_factory.mktemp("rp")
    return run_replay("2007-10", "2009-07", log_path=d / "r.jsonl", csv_dir=d, csv_name="r.csv"), d


def test_short_replay_end_to_end(short_replay):
    res, d = short_replay
    log = DecisionLog(res.log_path)
    assert log.mode == MODE_REPLAY and log.verify() == 2 * res.runs
    recs = [e for e in log.entries() if e["event"] == "recommendation"]
    assert all(e["mode"] == "replay" and e["replay"]["skipped"].get("T3") for e in recs)
    # GFC: T1 defend fires 2008-01 (35%), escalates 2008-03 (50%), redeploys 2009-06 (research dates)
    assert ("2008-01", "T1", "fired") in res.state_changes and ("2009-06", "T1", "released") in res.state_changes
    assert ("2008-03", "T1", "fired") in res.state_changes
    assert res.skipped["T3"] and "T1" not in res.skipped and "T4" not in res.skipped
    assert abs(res.sgov_weight["2008-03"] - 0.50) < 0.01
    # runs: every quarter-end + each state-change month
    months = {e["replay"]["month"] for e in recs}
    assert {"2007-12", "2008-03", "2008-06", "2008-01", "2009-06"} <= months
    assert "2008-02" not in months                              # no quarter-end, no state change
    with open(res.csv_path, newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and {r["mode"] for r in rows} == {"replay"} and {r["executed"] for r in rows} == {"False"}
    assert all(r["run_date"] <= "2009-08-03" for r in rows)


def test_replay_is_deterministic_and_needs_overwrite(short_replay, tmp_path):
    from recommend.history import run_replay
    res, d = short_replay
    with pytest.raises(FileExistsError):
        run_replay("2007-10", "2009-07", log_path=res.log_path)
    again = run_replay("2007-10", "2009-07", log_path=tmp_path / "r2.jsonl", csv_dir=tmp_path, csv_name="r.csv")
    assert (tmp_path / "r.csv").read_bytes() == res.csv_path.read_bytes()
    strip = lambda p: [{k: v for k, v in json.loads(l).items() if k not in ("recorded_at", "prev_hash", "entry_hash")}
                       for l in open(p)]
    assert strip(again.log_path) == strip(res.log_path)


def test_proxy_use_is_recorded_per_row(short_replay):
    res, d = short_replay
    for e in DecisionLog(res.log_path).entries():
        if e["event"] == "recommendation":
            x = e["replay"]
            assert x["unpriced"] == []                                   # every ticker priced
            assert set(x["price_proxies"]) >= {"SPMO", "QUAL", "SGOV"}  # pre-ETF in 2007-09
            assert "AVGO" in x["price_proxies"] if x["month"] < "2009-08" else "AVGO" not in x["price_proxies"]
            assert x["t2_proxy"]                                         # SPMO returns pre-2015 by proxy
    assert "TSM" not in res.proxies and res.proxies["AVGO"] == ("2007-10", "2009-07")


def test_cli_replay_and_export(tmp_path, capsys):
    from recommend.__main__ import main
    args = ["replay", "--start", "2008-01", "--end", "2008-06", "--replay-log", str(tmp_path / "r.jsonl"),
            "--out-dir", str(tmp_path), "--csv-name", "r.csv", "--phase6-dir", str(tmp_path / "p6"), "--no-compare"]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "hash chain intact" in out and (tmp_path / "r.csv").exists() and (tmp_path / "p6" / "decision_log.csv").exists()
    assert main(args) == 2                                       # refuses to append over an existing replay
    assert "exists" in capsys.readouterr().err
    assert main(args + ["--overwrite"]) == 0
    capsys.readouterr()
    assert main(["export-replay", "--replay-log", str(tmp_path / "r.jsonl"), "--out-dir", str(tmp_path / "x"),
                 "--csv-name", "r.csv"]) == 0
    assert (tmp_path / "x" / "r.csv").read_bytes() == (tmp_path / "r.csv").read_bytes()
    # the live CLI commands refuse the replay log
    rid = DecisionLog(tmp_path / "r.jsonl").run_ids()[0]
    assert main(["--log", str(tmp_path / "r.jsonl"), "approve", rid, "--approver", "Laura Gao"]) == 2
    assert main(["--log", str(tmp_path / "r.jsonl"), "execute", rid, "--by", "Laura Gao"]) == 2
