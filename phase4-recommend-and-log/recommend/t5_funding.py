"""January 2033 T5 transfer funding: which Section B holdings are sold to raise the transfer.

Setting ``t5_funding`` (recommend.toml / ``--t5-funding``):

- ``proportional_overweight`` (default; Claire-approved deviation from PRD §T5, Nov 29, 2026):
  the cash still needed (transfer - cash on hand) is raised by selling every holding that is
  overweight against Phase 3's post-transfer targets (target weight x (B - T)), each sale sized in
  proportion to that holding's dollar overweight. Because the overweights add up to at least the
  cash needed (sum of all over/underweights = transfer - cash), no holding is sold below its target
  before rounding.
- ``sgov_first``: SGOV first, then the most overweight holding, then pro-rata across what is left:
  the same order as Phase 3's optimize.transfer.plan_transfer (the original PRD order), applied to
  today's holdings.
- ``full_rebalance``: the previous Phase 4 behavior. A normal rebalance of the remaining B - T to
  Phase 3's post-transfer targets (this can buy underweight holdings).

In the two funding modes the transfer run never buys. The transfer only needs cash, and the
overweights always cover it, so no buy is required; underweight holdings wait for the next
rebalance run. Rounding and minimums, in that order:

1. Dollar sales are turned into whole shares (4-decimal shares with ``fractional``) by flooring,
   then topping up one share at a time until the sales cover the cash needed: first (proportional
   mode) on holdings that stay at or above target after the extra share, then by the largest
   unrounded remainder.
   Proceeds therefore cover the transfer (never overspend), the overshoot is under one share of
   the last holding topped up, and a holding ends below target only if no other holding has room
   (then by less than one share).
2. A sale under the minimum ($100), before or after rounding, is dropped (smallest first) and its
   dollars are re-spread over the remaining holdings, provided they still cover the need (overweight for proportional, holding value for
   sgov_first). Otherwise the sale is kept and listed in ``forced_small``, because the transfer must
   be funded.
3. Cash sweep: the overshoot stays as cash, except that whole SGOV shares it could buy are netted
   into an SGOV sale (sell fewer SGOV), as long as the reduced sale stays at or above the minimum.
   The sweep never buys SGOV in a funding run (no buys).
"""
from __future__ import annotations

import math

MODES = ("proportional_overweight", "sgov_first", "full_rebalance")
DEFAULT_MODE = "proportional_overweight"
DEVIATION = "Claire-approved deviation from PRD §T5"
KIND_T5, KIND_T5_SWEEP = "t5_funding", "t5_funding+sweep"


def check_mode(mode: str) -> str:
    if mode not in MODES:
        raise ValueError(f"t5_funding must be one of {', '.join(MODES)}; got {mode!r}")
    return mode


def _alloc(mode, need, elig, value, over, sgov):
    """Dollar sale per holding over the eligible set."""
    d = {k: 0.0 for k in elig}
    if need <= 0:
        return d
    if mode == "proportional_overweight":
        pos = {k: over[k] for k in elig if over[k] > 1e-9}
        tot = sum(pos.values())
        if tot <= 0:                                   # cannot happen with valid inputs; pro-rata by value
            pos = {k: value[k] for k in elig}
            tot = sum(pos.values())
        for k, o in pos.items():
            d[k] = min(value[k], need * o / tot)
        short = need - sum(d.values())
        if short > 1e-9:                               # only if eligible overweight < need: pro-rata on value left
            left = {k: value[k] - d[k] for k in elig}
            pool = sum(left.values())
            for k in elig:
                d[k] += short * left[k] / pool if pool > 0 else 0.0
        return d
    # sgov_first, as optimize.transfer.plan_transfer
    rem = need
    if sgov in elig:
        d[sgov] = min(rem, value[sgov])
        rem -= d[sgov]
    for ex, k in sorted(((over[k], k) for k in elig if k != sgov), reverse=True):
        if rem <= 1e-9 or ex <= 0:
            break
        s = min(rem, ex, value[k])
        d[k] += s
        rem -= s
    if rem > 1e-9:
        left = {k: value[k] - d[k] for k in elig}
        pool = sum(left.values())
        for k in elig:
            d[k] += rem * left[k] / pool if pool > 0 else 0.0
    return d


def _to_shares(d, need, held, price, over, frac, keep_target=True):
    q = 10 ** 4
    step = 1 / q if frac else 1.0
    fl = (lambda x: math.floor(x * q + 1e-9) / q) if frac else (lambda x: float(math.floor(x + 1e-9)))
    sh = {k: min(held[k], fl(d[k] / price[k])) for k in d}
    proceeds = sum(sh[k] * price[k] for k in d)
    guard = 0
    while proceeds < need - 1e-9:
        room = [k for k in d if sh[k] + step <= held[k] + 1e-9]
        if not room:
            raise ValueError("Section B cannot fund the T5 transfer")
        # prefer a holding that stays at or above its target after one more share, then the
        # largest unrounded remainder, then the largest overweight
        k = max(room, key=lambda k: (keep_target and over[k] - (sh[k] + step) * price[k] >= -1e-9,
                                     d[k] - sh[k] * price[k], over[k]))
        sh[k] = round(sh[k] + step, 4)
        proceeds += step * price[k]
        guard += 1
        if guard > 10_000_000:
            raise RuntimeError("T5 rounding loop did not converge")
    return sh


def fund_transfer(mode, *, transfer, cash, held, price, weights, investable, min_trade, frac, sweep_tk):
    """Return (sell shares by ticker, forced_small, sweep_shares_netted, overweight $ by ticker)."""
    value = {k: held[k] * price[k] for k in held if held[k] > 0 and price.get(k)}
    over = {k: value[k] - weights.get(k, 0.0) * investable for k in value}
    need = transfer - cash
    if need <= 1e-9:
        return {}, [], 0.0, over
    elig = [k for k in value if over[k] > 1e-9] if mode == "proportional_overweight" else list(value)
    cover = (lambda e: sum(max(0.0, over[k]) for k in e)) if mode == "proportional_overweight" \
        else (lambda e: sum(value[k] for k in e))
    forced: list[str] = []
    while True:
        d = _alloc(mode, need, elig, value, over, sweep_tk or "SGOV")
        sh = _to_shares(d, need, {k: held[k] for k in elig}, price, over, frac,
                        keep_target=mode == "proportional_overweight")
        # judged on the unrounded dollars too, so rounding a sub-minimum sale up to a whole share
        # (which would push that holding below its target) does not sneak it past the minimum
        small = sorted((k for k in elig if k not in forced
                        and (0 < sh[k] * price[k] < min_trade or 1e-9 < d[k] < min_trade)),
                       key=lambda k: max(d[k], sh[k] * price[k]))
        if not small:
            break
        k = small[0]
        rest = [x for x in elig if x != k]
        if rest and cover(rest) >= need - 1e-9:
            elig = rest                                 # drop it; re-spread its dollars
        else:
            forced.append(k)                            # the transfer needs it
    sh = {k: v for k, v in sh.items() if v > 0}
    n_sweep = 0.0
    if sweep_tk and sh.get(sweep_tk):
        extra = cash + sum(v * price[k] for k, v in sh.items()) - transfer
        n = float(math.floor(extra / price[sweep_tk] + 1e-9))
        n = min(n, sh[sweep_tk])
        while n > 0 and 0 < (sh[sweep_tk] - n) * price[sweep_tk] < min_trade:
            n -= 1
        if n > 0:
            sh[sweep_tk] -= n
            n_sweep = n
            if sh[sweep_tk] == 0:
                del sh[sweep_tk]
    return sh, forced, n_sweep, over
