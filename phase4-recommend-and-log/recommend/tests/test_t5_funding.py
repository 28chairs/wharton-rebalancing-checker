"""January 2033 T5 transfer funding modes (recommend/t5_funding.py)."""
import math

import pytest

from recommend.config import Phase4Config, load_config
from recommend.t5_funding import DEVIATION, MODES, fund_transfer
from recommend.trades import build_trade_plan
from .conftest import ALL_FIXTURES

DEV = "Claire-approved deviation from PRD §T5"
CFGS = [Phase4Config(), Phase4Config(min_trade_usd=0.0, sweep_to=None), Phase4Config(min_trade_usd=2500.0),
        Phase4Config(fractional=True), Phase4Config(fractional=True, min_trade_usd=250.0)]
CFG_IDS = ["default", "raw", "min2500", "frac", "frac-min250"]


def _rows(plan):
    return [(t.ticker, t.side, t.shares, t.amount, t.kind) for t in plan.trades]


def _over(run, plan):
    h, w = run.holdings, run.targets.weights
    return {k: h.shares(k) * h.price(k) - w.get(k, 0.0) * plan.investable_value for k in h.positions}


def test_setting_default_toml_and_validation(tmp_path):
    assert DEVIATION == DEV
    assert Phase4Config().t5_funding == "proportional_overweight"
    assert load_config().t5_funding == "proportional_overweight"          # recommend.toml
    f = tmp_path / "c.toml"
    f.write_text('[recommend]\nt5_funding = "sgov_first"\n')
    assert load_config(f).t5_funding == "sgov_first"
    f.write_text('[recommend]\nt5_funding = "sgov_last"\n')
    with pytest.raises(ValueError, match="t5_funding must be one of"):
        load_config(f)
    with pytest.raises(ValueError):
        Phase4Config(t5_funding="nope")


def test_proportional_overweight_jan2033(load):
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run)                      # default settings
    assert plan.t5_funding == "proportional_overweight"
    assert _rows(plan) == [("QUAL", "SELL", 398.0, 21758.66, "t5_funding"),
                           ("SGOV", "SELL", 169.0, 17019.99, "t5_funding"),
                           ("SPMO", "SELL", 18.0, 2232.0, "t5_funding")]
    assert plan.residual_cash == pytest.approx(60.65) and plan.total_buys == 0
    need = plan.transfer_to_section_a - run.holdings.cash
    over = _over(run, plan)
    sellers = {t.ticker for t in plan.trades}
    pos = {k: o for k, o in over.items() if o > 0}
    # every overweight holding is a seller unless its proportional share is under the $100 minimum
    # (here ANET ~$85 and NWSA/FIG/SCHL, a few dollars each); underweight holdings are never sold
    assert sellers <= set(pos) and sellers == {"QUAL", "SGOV", "SPMO"}
    assert all(need * pos[k] / sum(pos.values()) < 100 for k in set(pos) - sellers)
    pool = sum(over[k] for k in sellers)
    for t in plan.trades:
        # proportional to overweight; the share top-up (cover the need, keep each holding at or above
        # target) moves each sale by at most two shares from its exact proportional dollars
        assert abs(t.amount - need * over[t.ticker] / pool) < 2 * t.price
        assert f"of the ${pool:,.2f} overweight across the holdings sold" in t.reason
        assert t.post_trade_weight >= t.to_weight - 1e-9                 # never sold below target
        assert t.drivers == ["T5"] and DEV in t.reason and "overweight" in t.reason


def test_sgov_first_jan2033_matches_phase3_order(load):
    from optimize.transfer import plan_transfer
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, t5_funding="sgov_first")
    assert _rows(plan) == [("SGOV", "SELL", 407.0, 40988.97, "t5_funding")]
    assert plan.residual_cash == pytest.approx(38.97)
    assert DEV in plan.trades[0].reason and "sgov_first" in plan.trades[0].reason
    h = run.holdings
    held = {k: h.shares(k) * h.price(k) for k in h.positions}
    p3 = plan_transfer(run.run_date, run.section_a_value, held, dict(run.targets.weights), asof_date=run.asof_date)
    assert {k for k, v in p3["sales"].items() if v > 0} == {"SGOV"}
    # Phase 4 uses the $300 cash on hand first, then sells whole SGOV shares to cover the rest
    assert 0 <= plan.trades[0].amount - (p3["sales"]["SGOV"] - h.cash) < h.price("SGOV")


def test_sgov_first_falls_back_to_most_overweight(raw):
    """SGOV too small to cover the transfer: SGOV is sold out, then the most overweight (QUAL)."""
    from recommend.contract import RunInput
    d = raw("jan2033_t5_transfer")
    d["holdings"]["positions"]["SGOV"]["shares"] = 100          # ~$10k of SGOV
    d["holdings"]["positions"]["QUAL"]["shares"] += 1400        # B still >> T
    run = RunInput.from_dict(d)
    plan = build_trade_plan(run, t5_funding="sgov_first")
    s = {t.ticker: t for t in plan.trades}
    assert s["SGOV"].shares == 100 and "QUAL" in s and plan.total_buys == 0
    assert plan.total_sells + run.holdings.cash >= plan.transfer_to_section_a
    assert plan.residual_cash < max(t.price for t in plan.trades)
    assert all(DEV in t.reason for t in plan.trades)


def test_full_rebalance_keeps_previous_trades(load):
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, t5_funding="full_rebalance")
    assert _rows(plan) == [("QUAL", "SELL", 402.0, 21977.34, "rebalance"),
                           ("SGOV", "SELL", 164.0, 16516.44, "rebalance+sweep"),
                           ("SPMO", "SELL", 19.0, 2356.0, "rebalance"),
                           ("ANET", "SELL", 1.0, 174.73, "rebalance")]
    assert plan.residual_cash == pytest.approx(74.51)
    assert all(DEV in t.reason and "full_rebalance setting" in t.reason for t in plan.trades)


@pytest.mark.parametrize("cfg", CFGS, ids=CFG_IDS)
@pytest.mark.parametrize("mode", MODES)
def test_every_mode_funds_transfer_without_overspending(load, mode, cfg):
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, cfg, t5_funding=mode)
    T = plan.transfer_to_section_a
    assert plan.residual_cash >= -1e-6
    assert plan.cash_before + plan.total_sells - plan.total_buys - T == pytest.approx(plan.residual_cash, abs=0.05)
    sg = [t for t in plan.trades if t.ticker == "SGOV"]
    assert len(sg) <= 1
    assert all(DEV in t.reason for t in plan.trades)
    for t in plan.trades:
        assert t.shares <= t.current_shares or t.side == "BUY"
        if not cfg.fractional:
            assert float(t.shares).is_integer()
        assert t.amount >= cfg.min_trade_usd or t.ticker in plan.forced_small
    if mode != "full_rebalance":
        assert plan.total_buys == 0 and all(t.side == "SELL" for t in plan.trades)
        assert not plan.skipped_small and plan.residual_cash < max(t.price for t in plan.trades)
        assert all(t.kind in ("t5_funding", "t5_funding+sweep") for t in plan.trades)


def test_minimum_forces_a_needed_sale(load):
    """$2,500 minimum: SPMO's proportional share (~$2,290) is under it, but QUAL + SGOV overweight alone
    can't cover the transfer, so SPMO is kept and reported as forced."""
    from recommend.report import render_markdown
    run = load("jan2033_t5_transfer")
    plan = build_trade_plan(run, Phase4Config(min_trade_usd=2500.0))
    assert plan.forced_small == ["SPMO"]
    assert "the transfer needs the cash" in next(t for t in plan.trades if t.ticker == "SPMO").reason
    assert "because the T5 transfer needs the cash: SPMO" in render_markdown(run, plan)


def test_minimum_drop_respreads_when_covered():
    """A sub-minimum share is dropped and re-spread when the others still cover the need."""
    held = {"A": 100.0, "B": 100.0, "C": 10.0}
    price = {"A": 10.0, "B": 10.0, "C": 10.0}
    w = {"A": 0.3, "B": 0.3, "C": 0.4}               # investable 1,000 - 300 = 700 (incl. cash 0)
    sells, forced, n, over = fund_transfer("proportional_overweight", transfer=500.0, cash=0.0, held=held,
                                           price=price, weights=w, investable=700.0, min_trade=100.0,
                                           frac=False, sweep_tk=None)
    # over: A 790, B 790, C <0 -> C never sold; A, B split 50/50
    assert sells == {"A": 25.0, "B": 25.0} and not forced and n == 0
    p = {"A": 10.0, "B": 10.0, "C": 10.0}
    sells, forced, *_ = fund_transfer("proportional_overweight", transfer=500.0, cash=0.0,
                                      held={"A": 100.0, "B": 3.0, "C": 20.0}, price=p,
                                      weights={"A": 0.55, "B": 0.02, "C": 0.43}, investable=730.0,
                                      min_trade=100.0, frac=False, sweep_tk=None)
    # overweight A $598.50, B $15.40; C underweight. B's share ($12.54) is under $100 and A's overweight
    # alone covers $500 -> B dropped, A sells all of it
    assert sells == {"A": 50.0} and not forced
    # when the rest can't cover the need the small sale is kept (forced)
    sells, forced, *_ = fund_transfer("proportional_overweight", transfer=500.0, cash=0.0,
                                      held={"A": 100.0, "B": 3.0}, price={"A": 10.0, "B": 10.0},
                                      weights={"A": 0.97, "B": 0.03}, investable=530.0, min_trade=100.0,
                                      frac=False, sweep_tk=None)
    assert forced == ["B"] and sum(v * 10.0 for v in sells.values()) >= 500.0


def test_sweep_nets_into_sgov_sale_never_buys():
    """Rounding raises more than a whole SGOV share over the need: keep those SGOV (sell fewer)."""
    held = {"SGOV": 50.0, "X": 10.0}
    price = {"SGOV": 100.0, "X": 900.0}
    w = {"SGOV": 0.0, "X": 0.0}
    sells, forced, n, over = fund_transfer("proportional_overweight", transfer=2000.0, cash=0.0, held=held,
                                           price=price, weights=w, investable=12000.0 - 2000.0,
                                           min_trade=100.0, frac=False, sweep_tk="SGOV")
    # proportional: SGOV $714 -> 7 sh, X $1,286 -> 1 sh; top-up adds 1 X ($2,500 raised, $500 over);
    # the $500 keeps 5 SGOV unsold (sell 2 instead of 7), never a buy
    assert (sells, forced, n) == ({"SGOV": 2.0, "X": 2.0}, [], 5.0)
    proceeds = sum(v * price[k] for k, v in sells.items())
    assert proceeds >= 2000.0 and proceeds - 2000.0 < price["SGOV"]
    # a funding run with nothing to sell (cash covers the transfer) makes no trades and no sweep buy
    assert fund_transfer("proportional_overweight", transfer=50.0, cash=80.0, held=held, price=price,
                         weights=w, investable=1.0, min_trade=100.0, frac=False, sweep_tk="SGOV")[:3] == ({}, [], 0.0)


@pytest.mark.parametrize("name", [n for n in ALL_FIXTURES if n != "jan2033_t5_transfer"])
def test_mode_does_not_touch_other_runs(load, name):
    run = load(name)
    base = build_trade_plan(run)
    assert base.t5_funding == ""
    for m in MODES:
        p = build_trade_plan(run, t5_funding=m)
        assert [(t.ticker, t.side, t.shares, t.reason) for t in p.trades] == \
               [(t.ticker, t.side, t.shares, t.reason) for t in base.trades]


@pytest.mark.parametrize("mode", MODES)
def test_report_and_log_show_mode(load, tmp_path, mode):
    from recommend.decision_log import DecisionLog
    from recommend.pipeline import run_check
    run = load("jan2033_t5_transfer")
    res = run_check(run, log_path=tmp_path / "l.jsonl", report_dir=tmp_path,
                    cfg=Phase4Config(t5_funding=mode))
    assert f"T5 funding {mode}" in res.report_md and DEV in res.report_md
    rec = next(e for e in DecisionLog(tmp_path / "l.jsonl").entries() if e["event"] == "recommendation")
    assert rec["settings"]["t5_funding"] == mode


def test_cli_flag(tmp_path, capsys):
    from recommend.__main__ import main
    from .conftest import FIXTURES
    args = ["--log", str(tmp_path / "l.jsonl"), "run", "--input", str(FIXTURES / "jan2033_t5_transfer.json"),
            "--dry-run"]
    assert main(args) == 0
    assert "(T5 funding)" in capsys.readouterr().out
    assert main(args + ["--t5-funding", "sgov_first"]) == 0
    out = capsys.readouterr().out
    assert "Sell SGOV (T5 funding)" in out and "Sell QUAL" not in out
    assert main(args + ["--t5-funding", "full_rebalance"]) == 0
    assert "Sell ANET" in capsys.readouterr().out
