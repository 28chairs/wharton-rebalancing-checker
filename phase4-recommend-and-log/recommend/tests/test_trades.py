import pytest

from recommend.trades import build_trade_plan
from .conftest import ALL_FIXTURES


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_never_overspends_and_whole_shares(load, name):
    run = load(name)
    plan = build_trade_plan(run)
    assert plan.residual_cash >= 0
    for t in plan.trades:
        assert t.shares > 0 and float(t.shares).is_integer()
        assert t.side in ("BUY", "SELL")
        assert t.reason
        assert t.amount == pytest.approx(t.shares * t.price, abs=0.01)
        # rounding: post-trade weight within one share of the target, never above it
        assert t.post_trade_weight <= t.to_weight + 1e-9
        assert (t.to_weight - t.post_trade_weight) * plan.investable_value <= t.price + 1e-6
    # cash conservation: cash + sells - buys - transfer == residual
    assert plan.cash_before + plan.total_sells - plan.total_buys - plan.transfer_to_section_a == \
        pytest.approx(plan.residual_cash, abs=0.05)


def test_sells_listed_before_buys(load):
    plan = build_trade_plan(load("quarterly_t6_t2"))
    sides = [t.side for t in plan.trades]
    assert sides == sorted(sides, key=lambda s: s != "SELL")


def test_monthly_no_signal_no_trade(load):
    plan = build_trade_plan(load("monthly_no_signal"))
    assert plan.trades == []
    assert "No signal, no trade" in plan.no_trade_reason


def test_quarterly_no_signal_is_plain_rebalance(load):
    plan = build_trade_plan(load("quarterly_no_signal"))
    assert plan.trades
    assert all(t.drivers == ["rebalance"] for t in plan.trades)
    assert all(t.reason.startswith("Quarterly rebalance: ") and "now vs" in t.reason for t in plan.trades)


def test_t2_reason_names_trigger_and_values(load):
    plan = build_trade_plan(load("quarterly_t6_t2"))
    spmo = next(t for t in plan.trades if t.ticker == "SPMO")
    qual = next(t for t in plan.trades if t.ticker == "QUAL")
    assert spmo.side == "SELL" and qual.side == "BUY"
    assert spmo.reason.startswith("T2: SPMO trailed S&P 3 months, -1.80% total; shift ends 2031-07")
    assert "-10.0 pp" in spmo.reason and "+10.0 pp" in qual.reason
    assert "T6: glide step 2 of 10 toward 10/50/5/35 sets base 30.0%" in spmo.reason
    assert spmo.drivers[:2] == ["T2", "T6"]


def test_t3_trades_are_tagged(load):
    plan = build_trade_plan(load("quarterly_t3"))
    tagged = {t.ticker for t in plan.trades if "T3" in t.drivers}
    assert tagged == {"NWSA", "SHOP", "QUAL"}


def test_t1_defend_raises_sgov(load):
    plan = build_trade_plan(load("event_t1_defend"))
    sgov = next(t for t in plan.trades if t.ticker == "SGOV")
    assert sgov.side == "BUY" and sgov.to_weight == pytest.approx(0.35)
    assert "defensive (SGOV 35%)" in sgov.reason and "S&P -11.4% from 52-wk high" in sgov.reason
    # event run: drift is labelled as a plain rebalance, not a quarterly one
    assert not any("Quarterly" in t.reason for t in plan.trades)


def test_t5_transfer_funded_from_sgov(load):
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run)
    assert plan.transfer_to_section_a == 41_250.0
    assert plan.investable_value == pytest.approx(plan.section_b_value - 41_250.0)
    sgov = next(t for t in plan.trades if t.ticker == "SGOV")
    assert sgov.side == "SELL" and sgov.amount >= 41_250.0 - sgov.price
    assert sgov.drivers[0] == "T5"


def test_min_trade_skips_small_and_stays_funded(load):
    plan = build_trade_plan(load("quarterly_no_signal"), min_trade_usd=300)
    assert all(t.amount >= 300 for t in plan.trades)
    assert plan.skipped_small
    assert plan.residual_cash >= 0


def test_fractional_shares(load):
    plan = build_trade_plan(load("quarterly_no_signal"), fractional=True)
    assert any(not float(t.shares).is_integer() for t in plan.trades)
    assert 0 <= plan.residual_cash < 1.0


def test_held_name_missing_from_targets_is_sold(raw):
    from recommend.contract import RunInput
    d = raw("quarterly_no_signal")
    w = d["targets"]["weights"]
    w["QUAL"] += w.pop("FIG")
    plan = build_trade_plan(RunInput.from_dict(d))
    fig = next(t for t in plan.trades if t.ticker == "FIG")
    assert fig.side == "SELL" and fig.target_shares == 0
