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
    """S&P 500 month-end data for T1 (index level, ^GSPC). Names follow DATA_FORMATS.md v1.1."""
    t1_sp500_close: Optional[float]     # month-end close
    sp500_52w_high: Optional[float]     # 52-week high as of that close (252 trading days)
    t1_sma10: Optional[float]           # 10-month simple MA of month-end closes (incl. this month)
    asof_date: Optional[dt.date] = None  # last trading date in the month
    t1_sp500_dd: Optional[float] = None  # POSITIVE drawdown (0.10 = 10% below high); derived from close/high if None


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
    basis: str = "annual"                    # "annual" (fires T3) or "quarterly_yoy" (early warning only)
    filing_date: Optional[dt.date] = None    # SEC filing date of the period (staleness); None => see config
    filing_form: Optional[str] = None        # 10-K, 20-F, 10-Q, ... (logged only)


@dataclass(frozen=True)
class TechValuationInputs:
    """Tech-vs-market relative price-to-book (T4), French months only (no nowcast)."""
    t4_relpb_z: Optional[float]                 # 10-year z-score of log relative P/B
    rel_pb: Optional[float] = None              # level
    rel_pb_12m_ago: Optional[float] = None      # level 12 months earlier
    asof_date: Optional[dt.date] = None
    t4_relpb_d12: Optional[float] = None        # 12-month change in LOGS; used if given, else ln(rel_pb/rel_pb_12m_ago)


@dataclass(frozen=True)
class HoldingsInputs:
    """Current dollar values. Section A is a single read-only total (T5 input)."""
    section_b: Mapping[str, float]      # ticker -> dollars (SPMO, QUAL, SGOV, sleeve names)
    section_a_total: Optional[float]
    asof_date: Optional[dt.date] = None

    @property
    def section_b_total(self) -> float:
        return float(sum(self.section_b.values()))


@dataclass(frozen=True)
class CheckerInputs:
    as_of: dt.date                                          # calendar month-end of the data month
    month_complete: bool = True                             # False => no rule may fire (DATA_FORMATS.md)
    run_date: Optional[dt.date] = None                      # checker run date; None => next NYSE trading day after as_of
    market: Optional[MarketInputs] = None                   # T1
    momentum: Optional[MomentumInputs] = None               # T2
    fundamentals: Optional[Mapping[str, FundamentalsInput]] = None  # T3: annual fiscal-year figures (fire)
    fundamentals_quarterly: Optional[Mapping[str, FundamentalsInput]] = None  # T3 early warning only (logged)
    # T3 human gate, per name. True = confirm (halve); False = reject (one-time item).
    # Or a dict: {"decision": "confirm"|"reject"|"clear", "action": "halve"|"exit",
    #             "reviewer": str, "note": str}. "exit" only when all 3 tests failed;
    # "clear" removes a cut and is honoured only on a quarter-end run.
    t3_reviews: Mapping[str, object] = field(default_factory=dict)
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
        """Accepts the v1.1 names; the pre-Phase-1 names (sp500_close, sp500_ma10,
        rel_pb_zscore, data_date) are read as aliases."""
        def g(x, *names):
            for n in names:
                if x.get(n) is not None:
                    return x[n]
            return None

        def fund(m):
            return {k: FundamentalsInput(v.get("eps_latest", v.get("eps")), v.get("eps_year_ago", v.get("eps_prior")),
                                         v.get("roe_latest", v.get("roe")), v.get("roe_year_ago", v.get("roe_prior")),
                                         v.get("debt_ebitda_latest", v.get("debt_ebitda")),
                                         v.get("debt_ebitda_year_ago", v.get("debt_ebitda_prior")),
                                         _date(v.get("period_end")), v.get("basis", "annual"),
                                         _date(v.get("filing_date")), v.get("filing_form"))
                    for k, v in m.items()} if m else None
        m, mo, t, h = d.get("market"), d.get("momentum"), d.get("tech"), d.get("holdings")
        return cls(
            as_of=_date(d.get("as_of") or d.get("asof_date")),
            month_complete=bool(d.get("month_complete", True)),
            run_date=_date(d.get("run_date")),
            market=MarketInputs(g(m, "t1_sp500_close", "sp500_close"), g(m, "sp500_52w_high"),
                                g(m, "t1_sma10", "sp500_ma10"), _date(g(m, "asof_date", "data_date")),
                                g(m, "t1_sp500_dd")) if m else None,
            momentum=MomentumInputs(list(mo["spmo_returns"]), list(mo["sp500_returns"]),
                                    list(mo["months"]) if mo.get("months") else None) if mo else None,
            fundamentals=fund(d.get("fundamentals")),
            fundamentals_quarterly=fund(d.get("fundamentals_quarterly")),
            t3_reviews=dict(d.get("t3_reviews") or {}),
            tech=TechValuationInputs(g(t, "t4_relpb_z", "rel_pb_zscore"), g(t, "rel_pb"), g(t, "rel_pb_12m_ago"),
                                     _date(g(t, "asof_date", "data_date")), g(t, "t4_relpb_d12")) if t else None,
            holdings=HoldingsInputs(dict(h["section_b"]), h.get("section_a_total"),
                                    _date(g(h, "asof_date", "data_date"))) if h else None,
        )
