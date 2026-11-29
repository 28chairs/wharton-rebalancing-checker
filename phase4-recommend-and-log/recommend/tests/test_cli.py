import csv

from recommend.__main__ import main
from .conftest import FIXTURES


def test_cli_end_to_end(tmp_path, capsys):
    log = str(tmp_path / "log.jsonl")
    reports = str(tmp_path / "reports")
    assert main(["--log", log, "run", "--input", str(FIXTURES / "quarterly_t6_t2.json"), "--reports", reports]) == 0
    out = capsys.readouterr().out
    rid = next(l.split(": ")[1].split()[0] for l in out.splitlines() if l.startswith("Run ID:"))
    assert (tmp_path / "reports" / f"report-{rid}.md").exists()

    assert main(["--log", log, "execute", rid, "--by", "Claire Huang"]) == 2       # gate holds
    assert "no human approval" in capsys.readouterr().err
    assert main(["--log", log, "approve", rid, "--approver", "Laura Gao"]) == 0
    assert main(["--log", log, "execute", rid, "--by", "Claire Huang"]) == 0
    assert main(["--log", log, "verify"]) == 0
    out_csv = tmp_path / "runs.csv"
    assert main(["--log", log, "export-csv", "--out", str(out_csv)]) == 0
    row = next(csv.DictReader(open(out_csv)))
    assert row["executed"] == "True" and row["approver"] == "Laura Gao"


def test_cli_dry_run_writes_nothing(tmp_path, capsys):
    log = tmp_path / "log.jsonl"
    assert main(["--log", str(log), "run", "--input", str(FIXTURES / "quarterly_t3.json"), "--dry-run"]) == 0
    assert not log.exists()


def test_cli_rejects_bad_input(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text((FIXTURES / "jan2033_t5_transfer.json").read_text().replace("2033-01-03", "2031-01-03"))
    assert main(["--log", str(tmp_path / "l.jsonl"), "run", "--input", str(bad), "--dry-run"]) == 2
    assert "January 2033" in capsys.readouterr().err


def test_cli_settings_flags(tmp_path, capsys):
    fx = str(FIXTURES / "quarterly_no_signal.json")
    assert main(["--log", str(tmp_path / "l"), "run", "--input", fx, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Buy SGOV (cash sweep)" in out and "Buy FIG" not in out          # $100 min skips the $35 FIG buy
    assert main(["--log", str(tmp_path / "l"), "run", "--input", fx, "--dry-run",
                 "--no-sweep", "--min-trade", "0"]) == 0
    out = capsys.readouterr().out
    assert "cash sweep" not in out and "Buy FIG" in out
