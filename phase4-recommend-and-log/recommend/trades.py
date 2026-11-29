"""Trade list: current holdings -> target weights, in dollars and shares."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .config import Phase4Config
from .contract import RunInput
from .reasons import fmt_w, trade_reason
from .t5_funding import DEVIATION, KIND_T5, KIND_T5_SWEEP, check_mode, fund_transfer

FRACTIONAL_DP = 4  # share precision when fractional shares are enabled
KIND_REBALANCE, KIND_SWEEP, KIND_NETTED = "rebalance", "sweep", "rebalance+sweep"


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
    kind: str = "rebalance"    # "rebalance", "sweep" (cash sweep only), "rebalance+sweep" (netted),
                               # "t5_funding" / "t5_funding+sweep" (Jan 2033 transfer funding sale)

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
    sweep_shares: float = 0.0         # shares the sweep added to (or kept in) the sweep ticker's trade
    sweep_note: str = ""              # set when the netted sweep trade was dropped (under the minimum)
    forced_small: list[str] = field(default_factory=list)  # sells kept under the minimum to fund the T5 transfer
    t5_funding: str = ""              # funding mode used, set only in a T5 transfer run

    @property
    def total_sells(self) -> float:
        return sum(t.amount for t in self.trades if t.side == "SELL")

    @property
    def total_buys(self) -> float:
        return sum(t.amount for t in self.trades if t.side == "BUY")

    @property
    def sweep(self) -> Trade | None:
        return next((t for t in self.trades if t.kind in (KIND_SWEEP, KIND_NETTED)), None)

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
                     fractional: bool | None = None, sweep_to: str | None | bool = None,
                     t5_funding: str | None = None) -> TradePlan:
    """Compute the trade list.

    - Target shares are FLOORED (whole shares by default) so the plan never spends more
      cash than Section B has (no leverage).
    - Trades smaller than ``min_trade_usd`` (default $100) are skipped; if that leaves too
      little cash, the biggest buys are trimmed a share at a time.
    - Leftover cash is swept into ``sweep_to`` (default SGOV) in whole shares and NETTED with that
      ticker's rebalance trade, so a run has at most one SGOV trade (never a sell and a buy).
      The row's kind is "rebalance+sweep" when both parts are non-zero, "sweep" when there was no
      rebalance leg. The $100 minimum applies to the NET trade; if the net is under it, SGOV is
      left untouched and any resulting shortfall trims the biggest buys a share at a time (never
      overspend). ``sweep_to=False``/``None`` turns the sweep off; SGOV is then an ordinary line.
    - PRD Section 3 "no signal, no trade": see ``RunInput.trades_due``.
    - January 2033 T5 transfer run: ``t5_funding`` picks how the transfer is raised (see
      t5_funding.py). The default "proportional_overweight" and "sgov_first" only sell;
      "full_rebalance" rebalances the remaining value as below.
    """
    cfg = cfg or Phase4Config()
    if min_trade_usd is not None:
        cfg = cfg.with_overrides(min_trade_usd=min_trade_usd)
    if fractional is not None:
        cfg = cfg.with_overrides(fractional=fractional)
    sweep_tk = cfg.sweep_to if sweep_to is None else (sweep_to or None)
    mode = check_mode(t5_funding or cfg.t5_funding)

    h = run.holdings
    total = h.market_value
    transfer = run.targets.transfer_to_section_a
    investable = total - transfer
    w = run.targets.weights
    frac = cfg.fractional

    forced: list[str] = []

    def plan(trades, residual, skipped=(), before=None, n_sweep=0.0, note=""):
        return TradePlan(total, investable, h.cash, round(residual, 2), transfer, trades,
                         skipped_small=list(skipped), min_trade_usd=cfg.min_trade_usd, sweep_to=sweep_tk,
                         residual_before_sweep=round(residual if before is None else before, 2),
                         sweep_shares=n_sweep, sweep_note=note, forced_small=list(forced),
                         t5_funding=mode if transfer > 0 else "")

    if not run.trades_due():
        p = plan([], h.cash)
        p.no_trade_reason = ("No signal, no trade: not a quarter-end run and no trigger changed state.")
        return p

    tickers = list(dict.fromkeys(list(w.keys()) + list(h.positions.keys())))
    if sweep_tk and sweep_tk not in tickers and h.price(sweep_tk):
        tickers.append(sweep_tk)
    price = {tk: h.price(tk) for tk in tickers}
    sweep_on = bool(sweep_tk) and bool(price.get(sweep_tk))
    current = {tk: h.shares(tk) for tk in tickers}
    if transfer > 0 and mode != "full_rebalance":
        return _funding_plan(run, cfg, mode, plan, forced, tickers, price, current, sweep_tk, investable)

    target = {tk: _floor_shares(w.get(tk, 0.0) * investable, price[tk], frac) if price[tk] else 0.0
              for tk in tickers}

    wanted = dict(target)                     # before the minimum-trade rule
    skipped_small: list[str] = []
    if cfg.min_trade_usd > 0:
        for tk in tickers:
            if sweep_on and tk == sweep_tk:
                continue                      # judged on the net (rebalance + sweep) amount below
            d = target[tk] - current[tk]
            if d != 0 and abs(d) * price[tk] < cfg.min_trade_usd:
                target[tk] = current[tk]
                skipped_small.append(tk)

    def residual() -> float:
        return investable - sum(target[tk] * price[tk] for tk in tickers if price[tk])

    step = 10 ** -FRACTIONAL_DP if frac else 1.0

    def trim() -> None:
        """Never overspend: trim the biggest buys a share at a time until cash covers them. A buy
        trimmed below the minimum is dropped. If no buys are left (e.g. a T5 transfer needs cash
        from sells the minimum skipped), the biggest skipped sell is restored."""
        guard = 0
        while residual() < -1e-6:
            buys = sorted((tk for tk in tickers if target[tk] > current[tk]),
                          key=lambda tk: (target[tk] - current[tk]) * price[tk], reverse=True)
            if not buys:
                sells = sorted((tk for tk in skipped_small if wanted[tk] < target[tk]),
                               key=lambda tk: (target[tk] - wanted[tk]) * price[tk], reverse=True)
                if not sells:
                    raise ValueError("cannot fund buys without leverage; check inputs")
                target[sells[0]] = wanted[sells[0]]
                skipped_small.remove(sells[0])
                forced.append(sells[0])
                continue
            b = buys[0]
            target[b] = max(current[b], round(target[b] - step, FRACTIONAL_DP))
            if 0 < (target[b] - current[b]) * price[b] < cfg.min_trade_usd:
                target[b] = current[b]
                if b not in skipped_small:
                    skipped_small.append(b)
            guard += 1
            if guard > 100000:
                raise RuntimeError("rounding loop did not converge")

    trim()

    # -- cash sweep, netted into the sweep ticker's own trade ---------------------------
    before = residual()
    n_sweep, leg, note = 0.0, 0.0, ""
    if sweep_on:
        sp = price[sweep_tk]
        leg = round(target[sweep_tk] - current[sweep_tk], FRACTIONAL_DP)   # rebalance part
        n_sweep = float(math.floor(before / sp + 1e-9))                    # whole shares of leftover
        target[sweep_tk] = target[sweep_tk] + n_sweep
        net = round(target[sweep_tk] - current[sweep_tk], FRACTIONAL_DP)
        if net != 0 and abs(net) * sp < cfg.min_trade_usd:
            target[sweep_tk] = current[sweep_tk]
            skipped_small.append(sweep_tk)
            note = (f"{sweep_tk} left unchanged: the net {sweep_tk} trade (rebalance "
                    f"{'+' if leg >= 0 else ''}{_num(leg)} sh, cash sweep +{_num(n_sweep)} sh = "
                    f"{'+' if net >= 0 else ''}{_num(net)} sh, ${abs(net) * sp:,.2f}) is under the "
                    f"${cfg.min_trade_usd:,.2f} minimum")
            n_sweep = 0.0
            trim()

    trades: list[Trade] = []
    for tk in tickers:
        d = round(target[tk] - current[tk], FRACTIONAL_DP)
        if d == 0:
            continue
        if sweep_on and tk == sweep_tk and n_sweep:
            trades.append(_sweep_trade(run, tk, d, leg, n_sweep, before, current[tk], target[tk],
                                       price[tk], w.get(tk, 0.0), investable))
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
    # sells first, then buys, biggest first; a pure cash-sweep row (no rebalance part) goes last
    trades.sort(key=lambda t: (t.kind == KIND_SWEEP, t.side != "SELL", -t.amount))
    if transfer > 0:                           # full_rebalance setting in the T5 transfer run
        for t in trades:
            t.reason += (f" | T5 transfer run, full_rebalance setting: the remaining B - T is rebalanced to "
                         f"Phase 3's post-transfer targets (the {DEVIATION} makes proportional_overweight "
                         f"the default)")
    return plan(trades, residual(), skipped_small, before, n_sweep, note)


def _funding_plan(run, cfg, mode, plan, forced, tickers, price, current, sweep_tk, investable) -> TradePlan:
    """T5 transfer run in a funding mode: sells only (t5_funding.py), no buys, no rebalance."""
    h, w, T = run.holdings, run.targets.weights, run.targets.transfer_to_section_a
    sells, forced_k, n_sweep, over = fund_transfer(
        mode, transfer=T, cash=h.cash, held=current, price=price, weights=w, investable=investable,
        min_trade=cfg.min_trade_usd, frac=cfg.fractional, sweep_tk=sweep_tk if price.get(sweep_tk or "") else None)
    forced.extend(forced_k)
    need = T - h.cash
    proceeds = sum(n * price[k] for k, n in sells.items())
    residual = h.cash + proceeds - T
    before = residual + n_sweep * (price[sweep_tk] if n_sweep else 0.0)
    tot_over = sum(max(0.0, o) for o in over.values())
    pool = sum(max(0.0, over.get(k, 0.0)) for k in sells)
    gs = run.targets.glide_step or {}
    glide = ""
    if run.targets.base == "glide" and gs.get("fraction") is not None:
        glide = f" (T6 glide {float(gs['fraction']) * PP_:.1f}% of the way to the end mix)"
    trades: list[Trade] = []
    for tk in tickers:
        n = sells.get(tk, 0.0)
        swept = n_sweep if tk == sweep_tk else 0.0
        if not n:
            continue
        p = price[tk]
        cur_w = current[tk] * p / investable
        tgt_w = w.get(tk, 0.0)
        post_w = (current[tk] - n) * p / investable
        cur_s, tgt_s = fmt_w(cur_w, tgt_w)
        ov = over.get(tk, 0.0)
        head = (f"T5 funding (proportional_overweight; {DEVIATION})" if mode == "proportional_overweight" else
                f"T5 funding (sgov_first setting: SGOV first, then the most overweight, then pro-rata, as Phase 3 "
                f"plan_transfer; the {DEVIATION} makes proportional_overweight the default)")
        txt = (f"{head}: sell {_num(n)} {tk} (${n * p:,.2f}) toward the ${T:,.2f} transfer to Section A "
               f"(${need:,.2f} needed after ${h.cash:,.2f} cash on hand). {tk} is {cur_s} of the post-transfer "
               f"value ${investable:,.2f} vs Phase 3 target {tgt_s}{glide}: ${ov:,.2f} "
               f"{'overweight' if ov >= 0 else 'underweight'}")
        if mode == "proportional_overweight" and pool > 0:
            txt += f", {ov / pool * PP_:.1f}% of the ${pool:,.2f} overweight across the holdings sold"
            if pool < tot_over - 0.005:
                txt += (f" (total overweight ${tot_over:,.2f}; shares under the ${cfg.min_trade_usd:,.2f} "
                        f"minimum re-spread)")
        txt += f"; ends at {fmt_w(post_w)}. No buys in the transfer run"
        if tk in forced:
            txt += f" (kept although under the ${cfg.min_trade_usd:,.2f} minimum: the transfer needs the cash)"
        if swept:
            txt += (f" | Cash sweep netted in: ${before:,.2f} raised over the transfer keeps {_num(swept)} {tk}, "
                    f"so the sale is {_num(n)} instead of {_num(n + swept)}")
        trades.append(Trade(ticker=tk, side="SELL", shares=n, price=p, amount=round(n * p, 2), from_weight=cur_w,
                            to_weight=tgt_w, post_trade_weight=post_w, current_shares=current[tk],
                            target_shares=current[tk] - n, reason=txt,
                            drivers=["T5"] + (["sweep"] if swept else []),
                            kind=KIND_T5_SWEEP if swept else KIND_T5))
    trades.sort(key=lambda t: -t.amount)
    return plan(trades, residual, [], before, n_sweep, "")


PP_ = 100.0


def _num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def _sweep_trade(run: RunInput, tk: str, net: float, leg: float, n: float, before: float,
                 cur_sh: float, tgt_sh: float, price: float, tgt_w: float, investable: float) -> Trade:
    """One row for the sweep ticker: its rebalance part plus the cash sweep, netted."""
    cur_w = cur_sh * price / investable if investable else 0.0
    post_w = tgt_sh * price / investable if investable else 0.0
    _, post_s = fmt_w(tgt_w, post_w)
    side = "BUY" if net > 0 else "SELL"
    sweep_txt = f"${before:,.2f} left over after whole-share rounding"
    if leg == 0:
        return Trade(ticker=tk, side=side, shares=abs(net), price=price, amount=round(abs(net) * price, 2),
                     from_weight=cur_w, to_weight=post_w, post_trade_weight=post_w, current_shares=cur_sh,
                     target_shares=tgt_sh, kind=KIND_SWEEP, drivers=["sweep"],
                     reason=(f"Cash sweep: {sweep_txt}; buy {_num(n)} {tk} so idle cash earns T-bill yield "
                             f"({tk} ends at {post_s} vs {fmt_w(tgt_w)} target)"))
    reb, drivers = trade_reason(run, tk, cur_w, tgt_w)
    leg_txt = f"{'buy' if leg > 0 else 'sell'} {_num(abs(leg))}"
    reason = (f"{reb} | Cash sweep netted in: {sweep_txt} adds {_num(n)} {tk}; the rebalance alone would "
              f"{leg_txt}, so the single net trade is {side.lower()} {_num(abs(net))} "
              f"({tk} ends at {post_s} vs {fmt_w(tgt_w)} target)")
    return Trade(ticker=tk, side=side, shares=abs(net), price=price, amount=round(abs(net) * price, 2),
                 from_weight=cur_w, to_weight=tgt_w, post_trade_weight=post_w, current_shares=cur_sh,
                 target_shares=tgt_sh, reason=reason, drivers=drivers + ["sweep"], kind=KIND_NETTED)
