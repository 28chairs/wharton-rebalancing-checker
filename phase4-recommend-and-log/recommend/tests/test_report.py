from recommend.reasons import not_fired_line
from recommend.report import render_markdown, render_text
from recommend.trades import build_trade_plan


def test_not_fired_summary_lists_each_with_values(load):
    run = load("quarterly_t6_t2")
    line = not_fired_line(run)
    assert line.startswith("Not fired: ")
    for frag in ("T1 (S&P -4.1% from 52-wk high, above 10-mo MA)", "T3 (no 2-of-3 fails)",
                 "T4 (z = 1.20, rel. P/B +6.0% in 12 mo)", "T5 (not scheduled: runs each January"):
        assert frag in line
    assert "T2 (" not in line and "T6 (" not in line


def test_skipped_triggers_shown_separately(load):
    line = not_fired_line(load("quarterly_t3"))
    assert "Skipped (data missing/stale): T4 (data date 2029-03-31" in line


def test_section7_text_block(load):
    run = load("quarterly_t6_t2")
    txt = render_text(run, build_trade_plan(run))
    first = txt.splitlines()[0]
    assert first.startswith("Run: 2031-01-02 (data as of 2030-12-31)  |  Section B value: $")
    assert first.endswith("Triggers fired: T6, T2")
    assert "Buy SGOV (cash sweep)" in txt
    assert "Sell SPMO" in txt and "Buy QUAL" in txt and "Residual cash:" in txt


def test_markdown_report(load):
    run = load("quarterly_t3")
    md = render_markdown(run, build_trade_plan(run), run_id="X", status="PENDING HUMAN APPROVAL")
    for frag in ("| Trade | From -> To weight | Shares | Price | Amount | Reason |",
                 "## Not fired", "## Triggers", "Nothing here has been executed",
                 "one-time items", "approve X --approver"):
        assert frag in md


def test_t2_mv_tilt_logged_in_notes(load):
    run = load("quarterly_t6_t2")
    md = render_markdown(run, build_trade_plan(run))
    assert "T2 mean-variance tilt (logged, not used): -7.3 pp" in md
