"""Phase 2 input interface (typed dataclasses).

Phase 1 (data pipeline, owned by Ling Long) has not landed yet. These
dataclasses are the explicit, minimal contract the trigger engine needs. Once
Phase 1 lands, write a thin adapter that maps its output onto CheckerInputs;
the rules themselves should not need to change.

Conventions
- Returns, drawdowns, weights and ratios are fractions (0.10 = 10%).
- ROE is a fraction (0.30 = 30%), so "3 points" = 0.03.
- Any group left as None is treated as missing: that trigger is skipped and the
  reason is logged (PRD Section 6: "never guesses").
- Derived series (52-week high, 10-month MA, tech z-score) are computed
  upstream by Phase 1, not here.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field, asdict
from typing import Mapping, Optional, Sequence


def _date(v) -> Optional[dt.date]:
    if v is None or isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v))


@dataclass(frozen=True)
class MarketInputs:
    """S&P 500 month-end data for T1 (index level, e.g. ^GSPC)."""
    sp500_close: Optional[float]        # month-end close
    sp500_52w_high: Optional[float]     # 52-week high as of that close (252 trading days in research)
    sp500_ma10: Optional[float]         # 10-month moving average of month-end closes
    data_date: Optional[dt.date] = None  # date of the close


@dataclass(frozen=True)
class MomentumInputs:
    """Monthly total returns, oldest first, ending with the as-of month (T2)."""
    spmo_returns: Sequence[float]
    sp500_returns: Sequence[float]
    months: Optional[Sequence[str]] = None   # "YYYY-MM" labels, oldest first (optional freshness check)


@dataclass(frozen=True)
class FundamentalsInput:
    """Latest vs year-earlier figures for one growth-sleeve name (T3).

    Pass None for any figure that is unavailable or not meaningful (for example
    Debt/EBITDA when EBITDA is negative). EPS change is only evaluated when the
    year-earlier EPS is positive.
    """
    eps_latest: Optional[float]
    eps_year_ago: Optional[float]
    roe_latest: Optional[float]
    roe_year_ago: Optional[float]
    debt_ebitda_latest: Optional[float]
    debt_ebitda_year_ago: Optional[float]
    period_end: Optional[dt.date] = None


@dataclass(frozen=True)
class TechValuationInputs:
    """Tech-vs-market relative price-to-book (T4). Levels, not logs."""
    rel_pb_zscore: Optional[float]
    rel_pb: Optional[float]
    rel_pb_12m_ago: Optional[float]
    data_date: Optional[dt.date] = None


@dataclass(frozen=True)
class HoldingsInputs:
    """Current dollar values. Section A is a single read-only total (T5 input)."""
    section_b: Mapping[str, float]      # ticker -> dollars (SPMO, QUAL, SGOV, sleeve names)
    section_a_total: Optional[float]
    data_date: Optional[dt.date] = None

    @property
    def section_b_total(self) -> float:
        return float(sum(self.section_b.values()))


@dataclass(frozen=True)
class CheckerInputs:
    as_of: dt.date                                          # month-end data date of this run
    market: Optional[MarketInputs] = None                   # T1
    momentum: Optional[MomentumInputs] = None               # T2
    fundamentals: Optional[Mapping[str, FundamentalsInput]] = None  # T3: only names with NEW data this run
    t3_reviews: Mapping[str, bool] = field(default_factory=dict)    # T3 gate: True = person confirmed no one-time item; False = one-time item, do not act
    tech: Optional[TechValuationInputs] = None              # T4
    holdings: Optional[HoldingsInputs] = None               # T5 (and Phase 4 trade sizing)

    # ---- JSON helpers -------------------------------------------------
    def to_dict(self) -> dict:
        def conv(o):
            if isinstance(o, dt.date):
                return o.isoformat()
            if isinstance(o, dict):
                return {k: conv(v) for k, v in o.items()}
            if isinstance(o, (list, tuple)):
                return [conv(v) for v in o]
            return o
        return conv(asdict(self))

    @classmethod
    def from_dict(cls, d: dict) -> "CheckerInputs":
        m = d.get("market")
        mo = d.get("momentum")
        f = d.get("fundamentals")
        t = d.get("tech")
        h = d.get("holdings")
        return cls(
            as_of=_date(d["as_of"]),
            market=MarketInputs(m.get("sp500_close"), m.get("sp500_52w_high"), m.get("sp500_ma10"),
                                _date(m.get("data_date"))) if m else None,
            momentum=MomentumInputs(list(mo["spmo_returns"]), list(mo["sp500_returns"]),
                                    list(mo["months"]) if mo.get("months") else None) if mo else None,
            fundamentals={k: FundamentalsInput(v.get("eps_latest"), v.get("eps_year_ago"), v.get("roe_latest"),
                                               v.get("roe_year_ago"), v.get("debt_ebitda_latest"),
                                               v.get("debt_ebitda_year_ago"), _date(v.get("period_end")))
                          for k, v in f.items()} if f else None,
            t3_reviews=dict(d.get("t3_reviews") or {}),
            tech=TechValuationInputs(t.get("rel_pb_zscore"), t.get("rel_pb"), t.get("rel_pb_12m_ago"),
                                     _date(t.get("data_date"))) if t else None,
            holdings=HoldingsInputs(dict(h["section_b"]), h.get("section_a_total"),
                                    _date(h.get("data_date"))) if h else None,
        )
