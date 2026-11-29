import datetime as dt

import pytest

from recommend.contract import (ContractError, RunInput, expected_glide_step, is_quarter_end_data_date,
                                next_weekday)


def test_calendar_helpers():
    assert is_quarter_end_data_date(dt.date(2030, 12, 31))
    assert is_quarter_end_data_date(dt.date(2029, 6, 29))       # Friday; 30th is a Saturday
    assert not is_quarter_end_data_date(dt.date(2029, 5, 31))
    assert next_weekday(dt.date(2029, 3, 30)) == dt.date(2029, 4, 2)
    # Phase 3 ten-step glide: 2030 Q4 = 1 ... January 2033 = 10
    assert expected_glide_step(dt.date(2030, 10, 1)) == 1
    assert expected_glide_step(dt.date(2031, 1, 2)) == 2
    assert expected_glide_step(dt.date(2033, 1, 3)) == 10
    assert expected_glide_step(dt.date(2030, 9, 30)) == 0


def test_fixture_dates_flow_through(load):
    run = load("quarterly_t6_t2")
    assert run.asof_date == dt.date(2030, 12, 31) and run.run_date == dt.date(2031, 1, 2)
    assert run.is_quarter_end and run.warnings == []


def test_missing_asof_is_inferred_with_warning(raw):
    d = raw("quarterly_t6_t2")
    del d["asof_date"]
    run = RunInput.from_dict(d)
    assert run.asof_inferred and run.asof_date == dt.date(2031, 1, 1)
    assert any("asof_date missing" in w for w in run.warnings)


def test_asof_after_run_date_rejected(raw):
    d = raw("quarterly_t6_t2")
    d["asof_date"] = "2031-01-05"
    with pytest.raises(ContractError, match="after run_date"):
        RunInput.from_dict(d)


def test_glide_step_mismatch_warns(raw):
    d = raw("quarterly_t6_t2")
    d["targets"]["glide_step"] = {"quarter": 3, "of": 10}
    run = RunInput.from_dict(d)
    assert any("glide quarter 3 differs" in w for w in run.warnings)


def test_run_type_derived_from_asof(raw):
    d = raw("quarterly_no_signal")
    del d["run_type"]
    assert RunInput.from_dict(d).run_type == "quarterly"
    d = raw("monthly_no_signal")
    del d["run_type"]
    assert RunInput.from_dict(d).run_type == "monthly"
