import datetime as dt

import pytest

from trigger_engine.inputs import HoldingsInputs, MarketInputs, TechValuationInputs
from trigger_engine.rules import evaluate_t1, evaluate_t4, evaluate_t5, stale_french, stale_prices
from trigger_engine.state import T1State, T4State
from trigger_engine.trading_calendar import is_trading_day, trading_days_after

AS_OF = dt.date(2029, 5, 31)        # month-end (Thursday); Memorial Day 2029-05-28


def days_back(n, ref=AS_OF):
    """A trading date exactly n trading days before ref."""
    d = ref
    while trading_days_after(d, ref) < n or not is_trading_day(d):
        d -= dt.timedelta(days=1)
    assert trading_days_after(d, ref) == n
    return d


def test_trading_day_count_skips_holiday():
    assert trading_days_after(dt.date(2029, 5, 25), dt.date(2029, 5, 29)) == 1    # Fri -> Tue over Memorial Day
    assert trading_days_after(AS_OF, AS_OF) == 0


@pytest.mark.parametrize("n,stale", [(4, False), (5, False), (6, True)])
def test_prices_limit_t1(cfg, n, stale):
    d = days_back(n)
    assert (stale_prices(d, AS_OF, cfg) is not None) == stale
    o = evaluate_t1(MarketInputs(85.0, 100.0, 95.0, d), T1State(), cfg, AS_OF)
    assert o.result.status == ("skipped" if stale else "fired")
    if stale:
        assert "6 trading days" in o.result.reason and o.state == T1State()


@pytest.mark.parametrize("n,stale", [(4, False), (5, False), (6, True)])
def test_prices_limit_t5_holdings(cfg, n, stale):
    ref = dt.date(2030, 1, 31)
    d = days_back(n, ref)
    o = evaluate_t5(HoldingsInputs({"SGOV": 1.0}, 320000.0, d), cfg, ref)
    assert o.result.status == ("skipped" if stale else "watch")


@pytest.mark.parametrize("months,stale", [(1, False), (2, False), (3, True)])
def test_french_limit_t4(cfg, months, stale):
    y, m = AS_OF.year, AS_OF.month - months
    import calendar
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    assert (stale_french(d, AS_OF, cfg) is not None) == stale
    o = evaluate_t4(TechValuationInputs(2.5, asof_date=d, t4_relpb_d12=0.3), T4State(), cfg, AS_OF)
    assert o.result.status == ("skipped" if stale else "fired")


def test_stale_t4_keeps_trim_state(cfg):
    on = T4State(True, "2029-01-31")
    o = evaluate_t4(TechValuationInputs(0.1, asof_date=dt.date(2029, 1, 31)), on, cfg, AS_OF)
    assert o.result.status == "skipped" and o.state == on and o.result.active


def test_future_dates_are_stale(cfg):
    assert stale_prices(dt.date(2029, 6, 1), AS_OF, cfg)
    assert stale_french(dt.date(2029, 6, 30), AS_OF, cfg)
