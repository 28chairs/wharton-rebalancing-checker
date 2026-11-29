import re
from dataclasses import replace
from pathlib import Path
import tomllib

import pytest

from trigger_engine.config import ConfigError, DEFAULT_CONFIG_PATH, config_from_dict


def test_prd_values_loaded(cfg):
    pf = cfg.portfolio
    assert pf.targets == {"SPMO": 0.35, "QUAL": 0.40, "SGOV": 0.05}
    assert pf.growth_total == pytest.approx(0.20)
    assert sum(pf.growth_sleeve[n] for n in pf.slices["ai_it"]) == pytest.approx(0.10)
    assert sum(pf.growth_sleeve[n] for n in pf.slices["laura_aligned"]) == pytest.approx(0.10)
    assert pf.max_single_sleeve_name == 0.03
    assert (cfg.t1.drawdown_defensive, cfg.t1.sgov_defensive) == (0.10, 0.35)
    assert (cfg.t1.drawdown_escalation, cfg.t1.sgov_escalation) == (0.15, 0.50)
    assert cfg.t1.redeploy_ma_months == 10
    assert (cfg.t2.consecutive_months, cfg.t2.min_total_shortfall) == (3, 0.015)
    assert (cfg.t2.shift_points, cfg.t2.hold_months) == (0.10, 6)
    assert cfg.t3.min_failed_tests == 2
    assert (cfg.t3.eps_decline, cfg.t3.roe_decline_points, cfg.t3.debt_ebitda_rise) == (0.10, 0.03, 0.5)
    assert (cfg.t4.z_entry, cfg.t4.rel_multiple_rise_12m, cfg.t4.z_restore) == (2.0, 0.25, 0.5)
    assert cfg.t5.reserve == 458112.0 and cfg.t5.watch_funded_ratio == 0.95
    assert cfg.t5.growth_path_rate == 0.07 and cfg.t5.projection_rate == 0.05
    assert cfg.t6.start.isoformat() == "2030-10-01" and cfg.t6.end.isoformat() == "2033-01-01"
    assert cfg.t6.steps == 9                       # quarters from start to end
    assert cfg.t6.end_weights == {"SPMO": 0.10, "QUAL": 0.50, "GROWTH": 0.05, "SGOV": 0.35}
    assert cfg.resolver.priority == ("T5", "T6", "T1", "T4", "T2", "T3")


def test_decisions_recorded_no_open_todos():
    text = DEFAULT_CONFIG_PATH.read_text()
    assert "TODO" not in text
    for key in ("allow_same_month_redeploy", "allow_deescalation", "shortfall_inclusive", "shortfall_aggregation",
                "cut_fraction_all_three_fail", "manual_clear_only_at_quarter_end", "rel_multiple_rise_12m",
                "prices_max_trading_days"):
        idx = text.index(key + " =")
        assert "DECISION" in text[max(0, idx - 900):idx], key
    for cite in ("line 56", "lines 64-67", "line 57", "line 83", "line 40", "line 39", "line 36", "line 49"):
        assert cite in text, cite
    assert "DECISION (Phase 3" in text            # equity_adjustment_mode decided by Phase 3


def test_engine_py_matching_values(cfg):
    assert cfg.t1.allow_same_month_redeploy is True and cfg.t1.allow_deescalation is False
    assert cfg.t2.shortfall_inclusive is False and cfg.t2.shortfall_aggregation == "sum"
    st = cfg.staleness
    assert (st.prices_max_trading_days, st.fundamentals_annual_max_days_after_filing,
            st.fundamentals_quarterly_max_days_after_filing, st.french_max_months_behind) == (5, 455, 120, 2)
    assert cfg.resolver.equity_adjustment_mode == "backtest"


def test_retired_staleness_key_rejected():
    raw = _raw()
    raw["staleness"]["fundamentals_max_days_after_filing"] = 120
    with pytest.raises(ConfigError, match="retired"):
        config_from_dict(raw)


def test_no_threshold_literals_in_rules():
    """Rule and engine code must read thresholds from config, not hard-code them."""
    root = Path(__file__).resolve().parent.parent / "trigger_engine"
    banned = ["0.35", "0.5", "0.50", "0.10", "0.15", "0.015", "0.03", "0.25", "0.95", "0.05", "0.07",
              "458112", "458,112", "300000", "2030", "2033", "2027", "2.0"]
    for f in ("rules.py", "engine.py"):
        code = "\n".join(l.split("#")[0] for l in (root / f).read_text().splitlines()
                         if not l.strip().startswith(('"', "'")))
        for b in banned:
            assert not re.search(r"(?<![\w.])" + re.escape(b) + r"(?![\w])", code), f"{b} in {f}"


def _raw():
    with open(DEFAULT_CONFIG_PATH, "rb") as fh:
        return tomllib.load(fh)


def test_bad_weights_rejected():
    raw = _raw()
    raw["portfolio"]["targets"]["SPMO"] = 0.40
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_sleeve_cap_enforced_in_config():
    raw = _raw()
    raw["portfolio"]["growth_sleeve"]["MSFT"] = 0.035
    raw["portfolio"]["growth_sleeve"]["AVGO"] = 0.02
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_threshold_change_flows_through(cfg):
    import datetime as dt
    from trigger_engine.inputs import MarketInputs
    from trigger_engine.rules import evaluate_t1
    from trigger_engine.state import T1State
    raw = _raw()
    raw["t1"]["drawdown_defensive"] = 0.08
    c2 = config_from_dict(raw)
    m = MarketInputs(91.0, 100.0, 95.0)
    d = dt.date(2029, 1, 31)
    assert evaluate_t1(m, T1State(), cfg, d).result.status == "not_fired"
    assert evaluate_t1(m, T1State(), c2, d).result.status == "fired"


@pytest.mark.parametrize("key,val", [("step_convention", "ten_step"), ("total_steps", 10)])
def test_retired_t6_keys_rejected(key, val):
    raw = _raw()
    raw["t6"][key] = val
    with pytest.raises(ConfigError, match="glide_mode"):
        config_from_dict(raw)


def test_t6_points_to_phase3_glide_mode():
    text = DEFAULT_CONFIG_PATH.read_text()
    t6 = text[text.index("[t6]"):text.index("[t6.end_weights]")]
    assert "glide_mode" in t6 and "DECISION" in t6 and "step_convention =" not in t6
