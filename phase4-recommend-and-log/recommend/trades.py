"""Trade list: current holdings -> target weights, in dollars and shares."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .contract import RunInput
from .reasons import trade_reason

FRACTIONAL_DP = 4  # share precision when fractional shares are enabled


@dataclass
class Trade:
    ticker: str
    side: str                  # "BUY" or "SELL"
    shares: float              # always positive
    price: float
    amount: float              # dollars, always positive
    from_weight: float         # current weight of Section B (pre-transfer value)
    to_weight: float           # target weight from Phase 3
    post_trade_weight: float   # weight actually reached after share rounding
    current_shares: float
    target_shares: float
    reason: str = ""
    drivers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TradePlan:
    section_b_value: float
    investable_value: float           # section_b_value - transfer
    cash_before: float
    residual_cash: float              # uninvested cash after trades (rounding residual)
    transfer_to_section_a: float
    trades: list[Trade]
    no_trade_reason: str = ""         # set when trades are suppressed (no signal, no trade)
    skipped_small: list[str] = field(default_factory=list)

    @property
    def total_sells(self) -> float:
        return sum(t.amount for t in self.trades if t.side == "SELL")

    @property
    def total_buys(self) -> float:
        return sum(t.amount for t in self.trades if t.side == "BUY")

    @property
    def residual_cash_weight(self) -> float:
        return self.residual_cash / self.investable_value if self.investable_value else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["trades"] = [t.to_dict() for t in self.trades]
        return d


def _floor_shares(dollars: float, price: float, fractional: bool) -> float:
    if dollars <= 0:
        return 0.0
    raw = dollars / price
    if fractional:
        q = 10 ** FRACTIONAL_DP
        return math.floor(raw * q + 1e-9) / q
    return float(math.floor(raw + 1e-9))


def build_trade_plan(run: RunInput, *, min_trade_usd: float = 0.0, fractional: bool = False) -> TradePlan:
    """Compute the trade list.

    Rounding: target shares are FLOORED (whole shares by default) so the plan
    never spends more cash than Section B has (no leverage). Leftover cash is
    reported as residual cash. Trades smaller than ``min_trade_usd`` are skipped.
    PRD Section 3 "no signal, no trade": a non-quarterly run with no fired or
    active trigger produces no trades.
    """
    h = run.holdings
    total = h.market_value
    transfer = run.targets.transfer_to_section_a
    investable = total - transfer
    w = run.targets.weights

    if run.run_type != "quarterly" and not run.driving:
        return TradePlan(total, investable, h.cash, h.cash, transfer, [],
                         no_trade_reason="No signal, no trade: no trigger fired and this is not a quarter-end run.")

    tickers = list(dict.fromkeys(list(w.keys()) + list(h.positions.keys())))
    price = {tk: h.price(tk) for tk in tickers}
    current = {tk: h.shares(tk) for tk in tickers}
    target = {tk: _floor_shares(w.get(tk, 0.0) * investable, price[tk], fractional) if price[tk] else 0.0
              for tk in tickers}

    skipped_small: list[str] = []
    if min_trade_usd > 0:
        for tk in tickers:
            d = target[tk] - current[tk]
            if d != 0 and abs(d) * price[tk] < min_trade_usd:
                target[tk] = current[tk]
                skipped_small.append(tk)

    def residual() -> float:
        return investable - sum(target[tk] * price[tk] for tk in tickers if price[tk])

    # Skipped small sells (or float noise) can leave a shortfall: trim the biggest buys.
    step = 10 ** -FRACTIONAL_DP if fractional else 1.0
    guard = 0
    while residual() < -1e-6:
        buys = sorted((tk for tk in tickers if target[tk] > current[tk]),
                      key=lambda tk: (target[tk] - current[tk]) * price[tk], reverse=True)
        if not buys:
            raise ValueError("cannot fund buys without leverage; check inputs")
        target[buys[0]] = max(current[buys[0]], round(target[buys[0]] - step, FRACTIONAL_DP))
        guard += 1
        if guard > 100000:
            raise RuntimeError("rounding loop did not converge")

    trades: list[Trade] = []
    for tk in tickers:
        d = round(target[tk] - current[tk], FRACTIONAL_DP)
        if d == 0:
            continue
        cur_w = current[tk] * price[tk] / total if total else 0.0
        tgt_w = w.get(tk, 0.0)
        reason, drivers = trade_reason(run, tk, cur_w, tgt_w)
        trades.append(Trade(
            ticker=tk, side="BUY" if d > 0 else "SELL", shares=abs(d), price=price[tk],
            amount=round(abs(d) * price[tk], 2), from_weight=cur_w, to_weight=tgt_w,
            post_trade_weight=target[tk] * price[tk] / investable if investable else 0.0,
            current_shares=current[tk], target_shares=target[tk], reason=reason, drivers=drivers,
        ))
    # Sells first (they fund the buys), then buys; biggest first within each side.
    trades.sort(key=lambda t: (t.side != "SELL", -t.amount))
    return TradePlan(total, investable, h.cash, round(residual(), 2), transfer, trades,
                     skipped_small=skipped_small)
