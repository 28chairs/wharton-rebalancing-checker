"""Shared portfolio replay + metric definitions.

Formulas are copied verbatim (in behavior) from research engine.run / engine.metrics so a
Phase 4 implementation is measured exactly the way the research numbers were produced:
  * start from w0 (default 35/40/20/5), value 1.0
  * each month: holdings grow by that month's returns; then the month-end decision applies
  * if the decision says rebalance: trade to target weights, pay 5 bps of dollars traded
  * metrics: CAGR, vol, Sharpe/Sortino on excess over RF, monthly max drawdown, Calmar
"""
import numpy as np, pandas as pd
ASSETS = ["MOM", "QUAL", "GRO", "CASH"]
BASE = np.array([0.35, 0.40, 0.20, 0.05])
COST = 0.0005

def replay(returns, targets, w0=None):
    """returns: DataFrame[ASSETS] indexed by monthly Period.
    targets: DataFrame indexed by the same periods with ASSETS target weights (decided at that
    month-end), bool 'rebalance', optional 'state' (str) used to count trigger events."""
    idx = targets.index
    R = returns.loc[idx, ASSETS].values
    TW = targets[ASSETS].values.astype(float)
    RB = targets["rebalance"].astype(bool).values
    h = BASE.copy() if w0 is None else np.array(w0, float)
    v0 = h.sum(); n = len(idx); vals = np.empty(n); turn = 0.0
    for i in range(n):
        h = h * (1 + R[i]); V = h.sum(); vals[i] = V
        if RB[i]:
            tw = TW[i]; new = V * tw; tr = np.abs(new - h).sum()
            h = new - COST * tr * tw; turn += tr / V
    vals = pd.Series(vals, index=idx)
    rets = vals.pct_change(); rets.iloc[0] = vals.iloc[0] / v0 - 1
    events = int((targets["state"] != targets["state"].shift()).iloc[1:].sum()) if "state" in targets else None
    return dict(rets=rets, vals=vals, turnover=turn / (n / 12), events=events, weights=targets[ASSETS].copy())

def metrics(rets, rf):
    rf = rf.reindex(rets.index)
    n = len(rets); wealth = (1 + rets).cumprod()
    cagr = wealth.iloc[-1] ** (12 / n) - 1
    vol = rets.std() * np.sqrt(12)
    ex = rets - rf
    sharpe = ex.mean() / rets.std() * np.sqrt(12)
    dn = np.sqrt((np.minimum(ex, 0) ** 2).mean()) * np.sqrt(12)
    sortino = ex.mean() * 12 / dn
    mdd = (wealth / wealth.cummax() - 1).min()
    return dict(CAGR=cagr, Vol=vol, Sharpe=sharpe, Sortino=sortino, MaxDD=mdd, Calmar=cagr / abs(mdd))

def glide_fn(end, start_month, end_month=60):
    """Research T6 glide (results2.py): linear by month index i of the 5-year window,
    from BASE at start_month to `end` at end_month (month 60 = Jan 2033 when month 0 = Jan 2028)."""
    end = np.array(end, float)
    def g(i):
        a = min(1.0, max(0.0, (i - start_month) / (end_month - start_month)))
        return (1 - a) * BASE + a * end
    return g
