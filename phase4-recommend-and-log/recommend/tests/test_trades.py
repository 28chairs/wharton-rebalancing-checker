import math

import pytest

from recommend.config import Phase4Config, load_config
from recommend.trades import build_trade_plan
from .conftest import ALL_FIXTURES

RAW = Phase4Config(min_trade_usd=0.0, sweep_to=None)   # pure rounding, no minimum, no sweep


def _conserves_cash(plan):
    assert plan.cash_before + plan.total_sells - plan.total_buys - plan.transfer_to_section_a == \
        pytest.approx(plan.residual_cash, abs=0.05)


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_raw_rounding_never_overspends_whole_shares(load, name):
    plan = build_trade_plan(load(name), RAW)
    assert plan.residual_cash >= 0 and plan.sweep is None
    for t in plan.trades:
        assert t.shares > 0 and float(t.shares).is_integer()
        assert t.side in ("BUY", "SELL") and t.reason
        assert t.amount == pytest.approx(t.shares * t.price, abs=0.01)
        # floor rounding: never above target, short of it by less than one share
        assert t.post_trade_weight <= t.to_weight + 1e-9
        assert (t.to_weight - t.post_trade_weight) * plan.investable_value <= t.price + 1e-6
    _conserves_cash(plan)


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_defaults_min_trade_and_sweep(load, name):
    plan = build_trade_plan(load(name))           # defaults: whole shares, $100 minimum, sweep to SGOV
    assert plan.min_trade_usd == 100.0 and plan.sweep_to == "SGOV"
    assert plan.residual_cash >= 0
    assert all(t.amount >= 100.0 for t in plan.trades)
    assert all(float(t.shares).is_integer() for t in plan.trades)
    sw = plan.sweep
    if sw:
        assert sw.ticker == "SGOV" and sw.side == "BUY" and sw.kind == "sweep"
        assert sw.reason.startswith("Cash sweep: $")
        assert plan.trades[-1] is sw                # shown as its own, last row
        assert plan.residual_cash < sw.price         # less than one more share left
        assert sw.shares == math.floor(plan.residual_before_sweep / sw.price)
    elif plan.trades:
        assert plan.residual_before_sweep < max(100.0, 100.71)
    _conserves_cash(plan)


def test_config_file_and_overrides(tmp_path, load):
    cfgfile = tmp_path / "r.toml"
    cfgfile.write_text('[recommend]\nmin_trade_usd = 0\nsweep_to = ""\n')
    cfg = load_config(cfgfile)
    assert cfg.min_trade_usd == 0 and cfg.sweep_to is None
    plan = build_trade_plan(load("quarterly_no_signal"), cfg)
    assert plan.sweep is None and any(t.amount < 100 for t in plan.trades)
    assert build_trade_plan(load("quarterly_no_signal"), cfg, sweep_to="SGOV").sweep is not None
    with pytest.raises(ValueError, match="unknown"):
        cfgfile.write_text('[recommend]\nbogus = 1\n')
        load_config(cfgfile)


def test_default_config_file_matches_defaults():
    assert load_config() == Phase4Config()


def test_sells_listed_before_buys(load):
    plan = build_trade_plan(load("quarterly_t6_t2"), RAW)
    sides = [t.side for t in plan.trades]
    assert sides == sorted(sides, key=lambda s: s != "SELL")


def test_monthly_no_signal_no_trade(load):
    plan = build_trade_plan(load("monthly_no_signal"))
    assert plan.trades == []
    assert "No signal, no trade" in plan.no_trade_reason


def test_quarterly_no_signal_is_plain_rebalance(load):
    plan = build_trade_plan(load("quarterly_no_signal"))
    main = [t for t in plan.trades if t.kind == "rebalance"]
    assert main
    assert all(t.drivers == ["rebalance"] for t in main)
    assert all(t.reason.startswith("Quarterly rebalance: ") and "now vs" in t.reason for t in main)
    assert {"NWSA", "FIG"} <= set(plan.skipped_small)      # $52.60 and $35.46 trades skipped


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
    sgov = next(t for t in plan.trades if t.ticker == "SGOV" and t.kind == "rebalance")
    assert sgov.side == "BUY" and sgov.to_weight == pytest.approx(0.35)
    assert "defensive (SGOV 35%)" in sgov.reason and "S&P -11.4% from 52-wk high" in sgov.reason
    assert not any("Quarterly" in t.reason for t in plan.trades)


def test_t5_transfer_rebalances_remaining_value(load):
    """Current behavior (pending Claire): Phase 4 applies Phase 3's post-transfer targets to
    B - T; it does NOT separately sell SGOV first. Funding comes from every overweight line."""
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, RAW)
    assert plan.transfer_to_section_a == 41_250.0
    assert plan.investable_value == pytest.approx(plan.section_b_value - 41_250.0)
    sells = {t.ticker: t.amount for t in plan.trades if t.side == "SELL"}
    assert sum(sells.values()) == pytest.approx(41_250.0 - run.holdings.cash + plan.residual_cash, abs=1.0)
    assert sells["SGOV"] < 41_250.0 and sells["QUAL"] > 0      # not SGOV-first
    sgov = next(t for t in plan.trades if t.ticker == "SGOV")
    assert sgov.drivers[0] == "T5"
    assert all(t.post_trade_weight <= t.to_weight + 1e-9 for t in plan.trades)


def test_min_trade_skips_small_and_stays_funded(load):
    plan = build_trade_plan(load("quarterly_no_signal"), min_trade_usd=300, sweep_to=False)
    assert all(t.amount >= 300 for t in plan.trades)
    assert plan.skipped_small
    assert plan.residual_cash >= 0


def test_fractional_shares(load):
    plan = build_trade_plan(load("quarterly_no_signal"), RAW, fractional=True)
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
