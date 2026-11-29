import datetime as dt

import pytest

from trigger_engine import CheckerInputs, EngineState, MarketInputs, evaluate
from trigger_engine.trading_calendar import is_trading_day, next_trading_day, nyse_holidays

D = dt.date


@pytest.mark.parametrize("asof,run", [
    (D(2030, 12, 31), D(2031, 1, 2)),    # PRD Section 7 sample: data 2030-12-31, run 2031-01-02 (Jan 1 holiday)
    (D(2029, 3, 31), D(2029, 4, 2)),     # Saturday -> Monday (Good Friday 2029 is Mar 30, before)
    (D(2031, 3, 31), D(2031, 4, 1)),     # weekday -> next weekday
    (D(2032, 12, 31), D(2033, 1, 3)),    # Friday; Saturday New Year's -> Monday Jan 3
    (D(2029, 6, 30), D(2029, 7, 2)),
    (D(2033, 1, 31), D(2033, 2, 1)),
    (D(2030, 4, 18), D(2030, 4, 22)),    # Thursday before Good Friday 2030-04-19
])
def test_next_trading_day(asof, run):
    assert next_trading_day(asof) == run


def test_holiday_rules():
    assert D(2030, 4, 19) in nyse_holidays(2030)          # Good Friday
    assert D(2031, 11, 27) in nyse_holidays(2031)         # Thanksgiving
    assert D(2032, 7, 5) in nyse_holidays(2032)           # July 4 on Sunday -> Monday
    assert D(2032, 12, 31) not in nyse_holidays(2032)     # no Friday close for Saturday New Year's
    assert not is_trading_day(D(2030, 6, 19))             # Juneteenth


def test_engine_and_state_carry_both_dates(cfg):
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31), market=MarketInputs(97.0, 100.0, 95.0)), None, cfg)
    d = r.to_dict()
    assert d["asof_date"] == "2030-12-31" and d["run_date"] == "2031-01-02"
    assert d["state"]["asof_date"] == "2030-12-31" and d["state"]["run_date"] == "2031-01-02"
    assert EngineState.from_json(r.state.to_json()).run_date == "2031-01-02"


def test_run_date_input_overrides_rule(cfg):
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31), run_date=D(2031, 1, 3)), None, cfg)
    assert r.run_date == D(2031, 1, 3) and r.state.run_date == "2031-01-03"
    with pytest.raises(ValueError):
        evaluate(CheckerInputs(as_of=D(2030, 12, 31), run_date=D(2030, 12, 30)), None, cfg)


def test_incomplete_month_output_has_dates(cfg):
    r = evaluate(CheckerInputs(as_of=D(2030, 12, 31), month_complete=False), None, cfg)
    assert r.to_dict()["run_date"] == "2031-01-02"
