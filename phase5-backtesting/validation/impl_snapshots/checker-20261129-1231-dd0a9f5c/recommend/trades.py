"""Trade list: current holdings -> target weights, in dollars and shares."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .config import Phase4Config
from .contract import RunInput
from .reasons import fmt_w, trade_reason

FRACTIONAL_DP = 4  # share precision when fractional shares are enabled


@dataclass
class Trade:
    ticker: str
    side: str                  # "BUY" or "SELL"
    shares: float              # always positive
    price: float
    amount: float              # dollars, always positive
    from_weight: float         # current weight, as % of the investable (post-transfer) value
    to_weight: float           # target weight from Phase 3
    post_trade_weight: float   # weight actually reached after share rounding (and the sweep)
    current_shares: float
    target_shares: float
    reason: str = ""
    drivers: list[str] = field(default_factory=list)
    kind: str = "rebalance"    # "rebalance" or "sweep"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TradePlan:
    section_b_value: float
    investable_value: float           # section_b_value - transfer
    cash_before: float
    residual_cash: float              # uninvested cash after all trades, including the sweep
    transfer_to_section_a: float
    trades: list[Trade]
    no_trade_reason: str = ""         # set when trades are suppressed (no signal, no trade)
    skipped_small: list[str] = field(default_factory=list)
    min_trade_usd: float = 0.0
    sweep_to: str | None = None
    residual_before_sweep: float = 0.0

    @property
    def total_sells(self) -> float:
        return sum(t.amount for t in self.trades if t.side == "SELL")

    @property
    def total_buys(self) -> float:
        return sum(t.amount for t in self.trades if t.side == "BUY")

    @property
    def sweep(self) -> Trade | None:
        return next((t for t in self.trades if t.kind == "sweep"), None)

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


def build_trade_plan(run: RunInput, cfg: Phase4Config | None = None, *, min_trade_usd: float | None = None,
                     fractional: bool | None = None, sweep_to: str | None | bool = None) -> TradePlan:
    """Compute the trade list.

    - Target shares are FLOORED (whole shares by default) so the plan never spends more
      cash than Section B has (no leverage).
    - Trades smaller than ``min_trade_usd`` (default $100) are skipped; if that leaves too
      little cash, the biggest buys are trimmed a share at a time.
    - Leftover cash is swept into ``sweep_to`` (default SGOV) in whole shares, shown as its own
      trade. ``sweep_to=False``/``None`` in config turns it off. The sweep also obeys the minimum.
    - PRD Section 3 "no signal, no trade": see ``RunInput.trades_due``.
    """
    cfg = cfg or Phase4Config()
    if min_trade_usd is not None:
        cfg = cfg.with_overrides(min_trade_usd=min_trade_usd)
    if fractional is not None:
        cfg = cfg.with_overrides(fractional=fractional)
    sweep_tk = cfg.sweep_to if sweep_to is None else (sweep_to or None)

    h = run.holdings
    total = h.market_value
    transfer = run.targets.transfer_to_section_a
    investable = total - transfer
    w = run.targets.weights
    frac = cfg.fractional

    def plan(trades, residual, skipped=(), before=None):
        return TradePlan(total, investable, h.cash, round(residual, 2), transfer, trades,
                         skipped_small=list(skipped), min_trade_usd=cfg.min_trade_usd, sweep_to=sweep_tk,
                         residual_before_sweep=round(residual if before is None else before, 2))

    if not run.trades_due():
        p = plan([], h.cash)
        p.no_trade_reason = ("No signal, no trade: not a quarter-end run and no trigger changed state.")
        return p

    tickers = list(dict.fromkeys(list(w.keys()) + list(h.positions.keys())))
    price = {tk: h.price(tk) for tk in tickers}
    current = {tk: h.shares(tk) for tk in tickers}
    target = {tk: _floor_shares(w.get(tk, 0.0) * investable, price[tk], frac) if price[tk] else 0.0
              for tk in tickers}

    skipped_small: list[str] = []
    if cfg.min_trade_usd > 0:
        for tk in tickers:
            d = target[tk] - current[tk]
            if d != 0 and abs(d) * price[tk] < cfg.min_trade_usd:
                target[tk] = current[tk]
                skipped_small.append(tk)

    def residual() -> float:
        return investable - sum(target[tk] * price[tk] for tk in tickers if price[tk])

    step = 10 ** -FRACTIONAL_DP if frac else 1.0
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
        # weights are % of the value the targets apply to (post-transfer value in a T5 run)
        cur_w = current[tk] * price[tk] / investable if investable else 0.0
        tgt_w = w.get(tk, 0.0)
        reason, drivers = trade_reason(run, tk, cur_w, tgt_w)
        trades.append(Trade(
            ticker=tk, side="BUY" if d > 0 else "SELL", shares=abs(d), price=price[tk],
            amount=round(abs(d) * price[tk], 2), from_weight=cur_w, to_weight=tgt_w,
            post_trade_weight=target[tk] * price[tk] / investable if investable else 0.0,
            current_shares=current[tk], target_shares=target[tk], reason=reason, drivers=drivers,
        ))
    trades.sort(key=lambda t: (t.side != "SELL", -t.amount))

    before = residual()
    # -- cash sweep (whole shares), its own trade ---------------------------------------
    if sweep_tk:
        sp = price.get(sweep_tk) or h.price(sweep_tk)
        if sp:
            n = float(math.floor(before / sp + 1e-9))
            if n > 0 and n * sp >= cfg.min_trade_usd:
                start = target.get(sweep_tk, current.get(sweep_tk, 0.0))
                target[sweep_tk] = start + n
                for t in trades:   # keep the main row's post-trade weight in step
                    if t.ticker == sweep_tk:
                        t.post_trade_weight = target[sweep_tk] * sp / investable
                pre_w = start * sp / investable if investable else 0.0
                tgt_w = w.get(sweep_tk, 0.0)
                post_w = target[sweep_tk] * sp / investable
                _, post_s = fmt_w(tgt_w, post_w)
                trades.append(Trade(
                    ticker=sweep_tk, side="BUY", shares=n, price=sp, amount=round(n * sp, 2),
                    from_weight=pre_w, to_weight=post_w, post_trade_weight=post_w,
                    current_shares=start, target_shares=target[sweep_tk], kind="sweep", drivers=["sweep"],
                    reason=(f"Cash sweep: ${before:,.2f} left over after whole-share rounding; buy {int(n)} "
                            f"{sweep_tk} so idle cash earns T-bill yield ({sweep_tk} ends at {post_s} vs "
                            f"{fmt_w(tgt_w)} target)"),
                ))
    return plan(trades, residual(), skipped_small, before)
