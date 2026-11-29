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
    assert "Sell SGOV (net, incl. sweep)" in txt and "Buy SGOV" not in txt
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
    assert "T2 mean-variance tilt (logged, not used): 7.0 pp SPMO->QUAL" in md


def test_glide_text_uses_fraction_and_handles_missing():
    from recommend.reasons import glide_text
    assert glide_text({"quarter": 2, "of": 10, "fraction": 2 / 27, "evaluated_month": "2030-12"}).startswith(
        "glide 7.4% (2/27) of the way from the starting IPS mix")
    s = glide_text({"quarter": 10, "of": 10, "fraction": 26 / 27, "evaluated_month": "2032-12"})
    assert "96.3% (26/27)" in s and "full end mix arrives with the next quarter-end trade" in s
    assert glide_text({"quarter": 3, "of": 10, "fraction": 0.3}).startswith("glide 30.0% of the way")
    assert glide_text({"quarter": 10, "of": 10, "fraction": 1.0}).startswith("glide complete")
    assert glide_text({"quarter": 1, "of": 10, "fraction": 0.0}).startswith("glide not yet moved")
    missing = glide_text({"quarter": 2, "of": 10})
    assert missing == ("glide toward SPMO 10 / QUAL 50 / SGOV 35 / growth 5 "
                       "(quarter 2 of 10 of the glide period; Phase 3 gave no glide fraction)")
    assert glide_text(None) == "glide toward SPMO 10 / QUAL 50 / SGOV 35 / growth 5"
    assert glide_text({"fraction": "bad"}).startswith("glide toward")
    for s in (missing, glide_text(None)):
        assert "step" not in s


def test_report_glide_section_and_missing_fraction(load):
    run = load("quarterly_t6_t2")
    md = render_markdown(run, build_trade_plan(run))
    assert "## Glide path" in md and "T6: glide 7.4% (2/27) of the way" in md
    assert "glide step" not in md.lower()
    run.targets.glide_step.pop("fraction")
    for t in run.triggers:
        if t.id == "T6":
            t.glide.pop("fraction", None)
    plan = build_trade_plan(run)
    md = render_markdown(run, plan)
    assert "Phase 3 gave no glide fraction" in md
    assert any("Phase 3 gave no glide fraction" in t.reason for t in plan.trades)
