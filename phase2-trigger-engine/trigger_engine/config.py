"""Load and validate config/thresholds.toml into typed, frozen dataclasses.

All rule code reads thresholds from these objects; nothing is hard-coded in
the rules.
"""
from __future__ import annotations

import datetime as dt
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "thresholds.toml"


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class PortfolioConfig:
    section_b_initial_value: float
    max_single_sleeve_name: float
    targets: Mapping[str, float]          # SPMO, QUAL, SGOV
    growth_sleeve: Mapping[str, float]    # 11 names
    slices: Mapping[str, tuple]

    @property
    def growth_total(self) -> float:
        return sum(self.growth_sleeve.values())

    @property
    def sleeve_names(self) -> tuple:
        return tuple(self.growth_sleeve.keys())

    def base_group_weights(self) -> dict:
        return {"SPMO": self.targets["SPMO"], "QUAL": self.targets["QUAL"],
                "GROWTH": self.growth_total, "SGOV": self.targets["SGOV"]}


@dataclass(frozen=True)
class CalendarConfig:
    quarter_end_months: tuple
    monthly_triggers_require_month_end: bool


@dataclass(frozen=True)
class StalenessConfig:
    prices_max_trading_days: int
    fundamentals_annual_max_days_after_filing: int
    fundamentals_quarterly_max_days_after_filing: int
    fundamentals_missing_filing_date: str
    french_max_months_behind: int


@dataclass(frozen=True)
class T1Config:
    drawdown_defensive: float
    sgov_defensive: float
    drawdown_escalation: float
    sgov_escalation: float
    drawdown_inclusive: bool
    high_window: str
    redeploy_ma_months: int
    redeploy_strictly_above: bool
    allow_same_month_redeploy: bool
    allow_deescalation: bool


@dataclass(frozen=True)
class T2Config:
    consecutive_months: int
    min_total_shortfall: float
    shortfall_inclusive: bool
    shortfall_aggregation: str
    shift_points: float
    hold_months: int
    mv_tilt_cap_points: float


@dataclass(frozen=True)
class T3Config:
    min_failed_tests: int
    eps_decline: float
    roe_decline_points: float
    debt_ebitda_rise: float
    cut_fraction: float
    destination: str
    require_human_confirmation: bool
    cut_fraction_all_three_fail: float
    allow_reviewer_exit_when_all_three_fail: bool
    manual_clear_only_at_quarter_end: bool


@dataclass(frozen=True)
class T4Config:
    z_entry: float
    rel_multiple_rise_12m: float
    z_restore: float
    trim_fraction: float
    destination: str
    z_window_years: int


@dataclass(frozen=True)
class T5Config:
    growth_path_base_value: float
    growth_path_base_year: int
    growth_path_rate: float
    watch_funded_ratio: float
    projection_rate: float
    reserve: float
    watch_years: tuple
    action_year: int
    check_month: int


@dataclass(frozen=True)
class T6Config:
    start: dt.date
    end: dt.date
    end_weights: Mapping[str, float]   # SPMO, QUAL, GROWTH, SGOV
    step_convention: str = "ten_step"
    total_steps: int = 10

    @property
    def steps(self) -> int:
        """Quarters from start to end (9 for Q4 2030 -> Jan 2033)."""
        return _quarter_index(self.end) - _quarter_index(self.start)


@dataclass(frozen=True)
class ResolverConfig:
    priority: tuple
    equity_adjustment_mode: str


@dataclass(frozen=True)
class Config:
    portfolio: PortfolioConfig
    calendar: CalendarConfig
    staleness: StalenessConfig
    t1: T1Config
    t2: T2Config
    t3: T3Config
    t4: T4Config
    t5: T5Config
    t6: T6Config
    resolver: ResolverConfig
    float_tolerance: float
    source_path: str = field(default="")


def _quarter_index(d: dt.date) -> int:
    return d.year * 4 + (d.month - 1) // 3


def load_config(path: Optional[str | Path] = None) -> Config:
    p = Path(path) if path else DEFAULT_CONFIG_PATH
    with open(p, "rb") as fh:
        raw = tomllib.load(fh)
    return config_from_dict(raw, source_path=str(p))


def config_from_dict(raw: dict, source_path: str = "") -> Config:
    try:
        pf = raw["portfolio"]
        portfolio = PortfolioConfig(
            section_b_initial_value=float(pf["section_b_initial_value"]),
            max_single_sleeve_name=float(pf["max_single_sleeve_name"]),
            targets={k: float(v) for k, v in pf["targets"].items()},
            growth_sleeve={k: float(v) for k, v in pf["growth_sleeve"].items()},
            slices={k: tuple(v) for k, v in pf["slices"].items()},
        )
        cal = raw["calendar"]
        calendar = CalendarConfig(
            quarter_end_months=tuple(cal["quarter_end_months"]),
            monthly_triggers_require_month_end=bool(cal["monthly_triggers_require_month_end"]),
        )
        st_raw = dict(raw["staleness"])
        if "fundamentals_max_days_after_filing" in st_raw:
            raise ConfigError("staleness.fundamentals_max_days_after_filing is retired: use "
                              "fundamentals_annual_max_days_after_filing and "
                              "fundamentals_quarterly_max_days_after_filing")
        staleness = StalenessConfig(**st_raw)
        t1 = T1Config(**raw["t1"])
        t2 = T2Config(**raw["t2"])
        t3 = T3Config(**raw["t3"])
        t4 = T4Config(**raw["t4"])
        r5 = dict(raw["t5"]); r5["watch_years"] = tuple(r5["watch_years"])
        t5 = T5Config(**r5)
        r6 = raw["t6"]
        t6 = T6Config(start=dt.date.fromisoformat(r6["start"]), end=dt.date.fromisoformat(r6["end"]),
                      end_weights={k: float(v) for k, v in r6["end_weights"].items()},
                      step_convention=r6.get("step_convention", "ten_step"),
                      total_steps=int(r6["total_steps"]))
        rr = raw["resolver"]
        resolver = ResolverConfig(priority=tuple(rr["priority"]),
                                  equity_adjustment_mode=rr["equity_adjustment_mode"])
        tol = float(raw["numerics"]["float_tolerance"])
    except KeyError as e:
        raise ConfigError(f"missing config key: {e}") from e
    except TypeError as e:
        raise ConfigError(f"bad config section: {e}") from e
    cfg = Config(portfolio, calendar, staleness, t1, t2, t3, t4, t5, t6, resolver, tol, source_path)
    validate_config(cfg)
    return cfg


def validate_config(cfg: Config) -> None:
    pf = cfg.portfolio
    tol = 1e-9
    total = pf.targets["SPMO"] + pf.targets["QUAL"] + pf.targets["SGOV"] + pf.growth_total
    if abs(total - 1.0) > tol:
        raise ConfigError(f"Section B target weights sum to {total}, not 1")
    for n, w in pf.growth_sleeve.items():
        if w > pf.max_single_sleeve_name + tol:
            raise ConfigError(f"{n} target {w} exceeds the sleeve-name cap")
    slice_names = [n for v in pf.slices.values() for n in v]
    if sorted(slice_names) != sorted(pf.growth_sleeve):
        raise ConfigError("slice membership does not match growth_sleeve names")
    ew = cfg.t6.end_weights
    if set(ew) != {"SPMO", "QUAL", "GROWTH", "SGOV"} or abs(sum(ew.values()) - 1.0) > tol:
        raise ConfigError("t6.end_weights must be SPMO/QUAL/GROWTH/SGOV summing to 1")
    if cfg.t6.steps <= 0:
        raise ConfigError("t6.end must be at least one quarter after t6.start")
    if cfg.t1.drawdown_escalation < cfg.t1.drawdown_defensive:
        raise ConfigError("t1 escalation drawdown must be >= defensive drawdown")
    if cfg.t6.step_convention not in ("ten_step", "nine_step_ends_q4_2032", "backtest"):
        raise ConfigError("t6.step_convention must be ten_step, nine_step_ends_q4_2032 or backtest")
    expect = cfg.t6.steps + 1 if cfg.t6.step_convention == "ten_step" else cfg.t6.steps
    if cfg.t6.total_steps != expect:
        raise ConfigError(f"t6.total_steps={cfg.t6.total_steps} does not match {cfg.t6.step_convention} "
                          f"from {cfg.t6.start} to {cfg.t6.end} (expected {expect})")
    if cfg.staleness.fundamentals_missing_filing_date not in ("use_period_end", "skip"):
        raise ConfigError("staleness.fundamentals_missing_filing_date must be 'use_period_end' or 'skip'")
    if cfg.t2.shortfall_aggregation not in ("sum", "compound"):
        raise ConfigError("t2.shortfall_aggregation must be 'sum' or 'compound'")
    if cfg.resolver.equity_adjustment_mode not in ("prd_literal", "backtest"):
        raise ConfigError("resolver.equity_adjustment_mode must be 'prd_literal' or 'backtest'")
    if sorted(cfg.resolver.priority) != ["T1", "T2", "T3", "T4", "T5", "T6"]:
        raise ConfigError("resolver.priority must list T1..T6 exactly once")
    for name in (cfg.t3.destination, cfg.t4.destination):
        if name not in pf.targets:
            raise ConfigError(f"destination {name} is not a Section B core holding")
