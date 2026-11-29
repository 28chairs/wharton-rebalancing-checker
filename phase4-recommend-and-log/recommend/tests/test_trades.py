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
        if plan.t5_funding in ("", "full_rebalance"):
            # floor rounding: never above target, short of it by less than one share
            assert t.post_trade_weight <= t.to_weight + 1e-9
            assert (t.to_weight - t.post_trade_weight) * plan.investable_value <= t.price + 1e-6
        else:   # T5 funding sale (default proportional_overweight): sells only, never below target here
            assert t.side == "SELL" and t.post_trade_weight >= t.to_weight - 1e-9
    _conserves_cash(plan)


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_defaults_min_trade_and_sweep(load, name):
    plan = build_trade_plan(load(name))           # defaults: whole shares, $100 minimum, sweep to SGOV
    assert plan.min_trade_usd == 100.0 and plan.sweep_to == "SGOV"
    assert plan.residual_cash >= 0
    assert all(t.amount >= 100.0 for t in plan.trades)
    assert all(float(t.shares).is_integer() for t in plan.trades)
    sgov = [t for t in plan.trades if t.ticker == "SGOV"]
    assert len(sgov) <= 1                           # one net SGOV trade at most
    sw = plan.sweep
    if sw:
        assert sw is sgov[0] and sw.kind in ("sweep", "rebalance+sweep")
        assert plan.residual_cash < sw.price         # less than one more share left
        assert plan.sweep_shares == math.floor(plan.residual_before_sweep / sw.price) > 0
        # net shares = rebalance part + sweep shares
        signed = sw.shares if sw.side == "BUY" else -sw.shares
        assert sw.target_shares - sw.current_shares == signed
        if sw.kind == "sweep":
            assert sw.side == "BUY" and sw.reason.startswith("Cash sweep: $") and plan.trades[-1] is sw
        else:
            assert " | Cash sweep netted in: $" in sw.reason and "single net trade is" in sw.reason
            assert "sweep" in sw.drivers
    elif plan.trades:
        assert plan.residual_cash < max(100.0, 100.71)
    _conserves_cash(plan)


@pytest.mark.parametrize("name", ALL_FIXTURES)
@pytest.mark.parametrize("cfg", [Phase4Config(), Phase4Config(min_trade_usd=0.0), Phase4Config(min_trade_usd=2500.0),
                                 Phase4Config(fractional=True), Phase4Config(fractional=True, min_trade_usd=250.0)],
                         ids=["default", "nomin", "min2500", "frac", "frac-min250"])
def test_never_both_sells_and_buys_sgov(load, name, cfg):
    plan = build_trade_plan(load(name), cfg)
    sides = {t.side for t in plan.trades if t.ticker == "SGOV"}
    assert len([t for t in plan.trades if t.ticker == "SGOV"]) <= 1 and sides != {"BUY", "SELL"}
    assert plan.residual_cash >= -1e-6
    # the minimum yields only for a sell the T5 transfer needs (cash must come from somewhere)
    assert all(t.amount >= cfg.min_trade_usd or (t.ticker in plan.forced_small and t.side == "SELL"
                                                 and plan.transfer_to_section_a > 0) for t in plan.trades)
    _conserves_cash(plan)


def test_t5_forced_small_sell_is_reported(load):
    from recommend.report import render_markdown
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, Phase4Config(min_trade_usd=2500.0))
    assert plan.forced_small == ["SPMO"] and plan.residual_cash >= 0
    assert "because the T5 transfer needs the cash: SPMO" in render_markdown(run, plan)


def test_netted_sweep_reduces_sgov_sale(load):
    """quarterly_t6_t2: the rebalance alone sells SGOV; the leftover cash keeps some of it."""
    run = load("quarterly_t6_t2")
    off = build_trade_plan(run, sweep_to=False)
    on = build_trade_plan(run)
    leg = next(t for t in off.trades if t.ticker == "SGOV")
    net = next(t for t in on.trades if t.ticker == "SGOV")
    assert leg.side == "SELL" and leg.kind == "rebalance" and off.sweep is None
    assert net.kind == "rebalance+sweep" and net.side == "SELL"
    assert net.shares == leg.shares - on.sweep_shares
    assert f"the rebalance alone would sell {int(leg.shares)}" in net.reason
    assert net.reason.startswith(leg.reason)        # rebalance/trigger reason kept, sweep appended
    others = lambda p: [(t.ticker, t.side, t.shares) for t in p.trades if t.ticker != "SGOV"]
    assert others(on) == others(off)                # only the SGOV row changes


def test_net_under_minimum_leaves_sgov_alone(load):
    """Fractional shares + $250 minimum: a net SGOV trade under $250 is dropped (SGOV untouched),
    noted in the plan, and the cash it would have used or freed stays uninvested / trims buys."""
    hit = []
    for name in ALL_FIXTURES:
        plan = build_trade_plan(load(name), Phase4Config(fractional=True, min_trade_usd=250.0))
        if plan.sweep_note:
            hit.append(name)
            assert "SGOV" in plan.skipped_small and not [t for t in plan.trades if t.ticker == "SGOV"]
            assert "under the $250.00 minimum" in plan.sweep_note and plan.sweep_shares == 0
            assert plan.residual_cash >= 0
    assert hit, "expected at least one fixture with a small net SGOV trade"


def test_no_sweep_keeps_old_behavior(load):
    """--no-sweep: SGOV is an ordinary line (own minimum check, no sweep, cash left over)."""
    plan = build_trade_plan(load("quarterly_no_signal"), sweep_to=False)
    assert plan.sweep is None and plan.sweep_shares == 0
    assert all(t.kind == "rebalance" for t in plan.trades)
    assert plan.residual_cash >= 100.71               # more than a share of SGOV left in cash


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
    assert ("T6 sets base 33.1% (IPS 35.0%; now 30.8%): glide 7.4% (2/27) of the way from the starting "
            "IPS mix to SPMO 10 / QUAL 50 / SGOV 35 / growth 5 (research schedule as of December 2030; "
            "quarter 2 of 10 of the glide period)") in spmo.reason
    assert "glide step" not in spmo.reason
    assert spmo.drivers[:2] == ["T2", "T6"]


def test_t3_trades_are_tagged(load):
    plan = build_trade_plan(load("quarterly_t3"))
    tagged = {t.ticker for t in plan.trades if "T3" in t.drivers}
    assert tagged == {"NWSA", "SHOP", "QUAL"}


def test_t1_defend_raises_sgov(load):
    plan = build_trade_plan(load("event_t1_defend"))
    sgov = next(t for t in plan.trades if t.ticker == "SGOV")
    assert sgov.side == "BUY" and sgov.to_weight == pytest.approx(0.35) and sgov.kind == "rebalance+sweep"
    assert "defensive (SGOV 35%)" in sgov.reason and "S&P -11.4% from 52-wk high" in sgov.reason
    assert not any("Quarterly" in t.reason for t in plan.trades)


def test_t5_transfer_full_rebalance_setting(load):
    """t5_funding = "full_rebalance" (the previous default): Phase 3's post-transfer targets are
    applied to B - T; funding comes from every overweight line, not SGOV first."""
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, RAW, t5_funding="full_rebalance")
    assert plan.transfer_to_section_a == 41_250.0 and plan.t5_funding == "full_rebalance"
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
