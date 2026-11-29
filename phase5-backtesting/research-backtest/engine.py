import numpy as np, pandas as pd
ASSETS = ["MOM", "QUAL", "GRO", "CASH"]
BASE = np.array([0.35, 0.40, 0.20, 0.05])
COST = 0.0005  # 5 bps per $ traded (assumption)

def default_cfg():
    return dict(
        t1=None,   # dict(mode='deploy'|'defend', th=0.10, frac=1.0, floor=0.0, scaled=None, exit='dd', exit_dd=0.05, def_cash=0.30)
        t2=None,   # dict(k=3, delta=0.0, shift=0.10, exit='k'|'hold', hold=6, dm=False)
        t4=None,   # dict(z=2.0, d12=None, trim=0.5, zexit=1.0, to='QUAL')
        glide=None # function(month_index)->weights (for horizon windows)
    )

def run(df, sig, cfg, start=None, end=None, w0=None, months=None, return_path=False):
    d = df.loc[start:end]; s = sig.loc[start:end]
    R = d[ASSETS].values; X = s["X"].values; DD = s["DD"].values
    SPX = s["SPX"].values; SMA = s["SMA10"].values; M24 = s["MKT24"].values
    Z = s["RELPB_Z"].values; D12 = s["RELPB_D12"].values
    n = len(d) if months is None else min(months, len(d))
    h = BASE.copy() if w0 is None else np.array(w0, float)
    t1 = cfg.get("t1"); t2 = cfg.get("t2"); t4 = cfg.get("t4"); glide = cfg.get("glide")
    t1_on = False; t1_f = 0.0; t1_maxdd = 0.0; t2_on = False; t2_age = 0; neg = 0; pos = 0; t4_on = False
    vals = np.empty(n); turn = 0.0; events = 0; tw_hist = []
    prev_state = None
    for i in range(n):
        h = h * (1 + R[i])
        V = h.sum(); vals[i] = V
        per = d.index[i]
        # ---- signals at month end
        # T2
        if t2:
            x = X[i]
            if t2.get("dm"):
                t2_on = M24[i] < 0
            else:
                neg = neg + 1 if x < 0 else 0
                pos = pos + 1 if x > 0 else 0
                k = t2["k"]
                cum = np.nansum(X[max(0, i-k+1):i+1])
                if not t2_on and neg >= k and cum < -t2.get("delta", 0.0):
                    t2_on = True; t2_age = 0
                elif t2_on:
                    t2_age += 1
                    if t2.get("exit", "k") == "k" and pos >= k: t2_on = False
                    if t2.get("exit") == "hold" and t2_age >= t2["hold"]: t2_on = False
        # T4
        if t4 and not np.isnan(Z[i]):
            cond = Z[i] > t4["z"]
            if t4.get("d12") is not None: cond = cond and D12[i] > t4["d12"]
            if not t4_on and cond: t4_on = True
            elif t4_on and Z[i] < t4["zexit"]: t4_on = False
        # T1
        if t1 and not np.isnan(DD[i]):
            dd = DD[i]
            if t1.get("tiers"):
                if dd >= t1["tiers"][0][0] and not t1_on: t1_on = True; t1_f = 1.0
                if t1_on: t1_maxdd = max(t1_maxdd, dd)
            elif t1.get("scaled"):
                a, b = t1["scaled"]; f = min(1.0, max(0.0, (dd - a) / (b - a)))
                if f > t1_f: t1_f = f; t1_on = t1_f > 0
            else:
                ok = (not t1.get("entry_sma")) or SPX[i] < SMA[i]
                if dd >= t1["th"] and ok and not t1_on: t1_on = True; t1_f = t1.get("frac", 1.0)
            if t1_on:
                ex = t1.get("exit", "dd")
                if (ex == "dd" and dd < t1.get("exit_dd", 0.05)) or (ex == "sma" and SPX[i] > SMA[i]):
                    t1_on = False; t1_f = 0.0; t1_maxdd = 0.0
        # ---- target weights
        tw = glide(i) if glide else BASE.copy()
        tw = np.array(tw, float)
        if t4 and t4_on:
            cut = t4["trim"] * tw[2]; tw[2] -= cut; tw[1] += cut
        if t2 and t2_on:
            sh = min(t2["shift"], tw[0]); tw[0] -= sh; tw[1] += sh
        if t1 and t1_on:
            if t1["mode"] == "deploy":
                floor = t1.get("floor", 0.0)
                move = t1_f * max(0.0, tw[3] - floor)
                eq = tw[:3]; tw[:3] = eq + move * eq / eq.sum(); tw[3] -= move
            else:
                dc = t1.get("def_cash", 0.30)
                if t1.get("tiers"):
                    dc = max([c_ for th_, c_ in t1["tiers"] if t1_maxdd >= th_] or [0.0])
                c = max(tw[3], dc); eq = tw[:3]
                tw[:3] = eq * (1 - c) / eq.sum(); tw[3] = c
        state = (t1_on, round(t1_f, 3), t2_on, t4_on, (sum(t1_maxdd >= th_ for th_, _ in t1['tiers']) if t1 and t1.get('tiers') and t1_on else 0))
        qend = per.month in (3, 6, 9, 12)
        if qend or (prev_state is not None and state != prev_state):
            if state != prev_state and prev_state is not None: events += 1
            new = V * tw; tr = np.abs(new - h).sum()
            h = new - COST * tr * tw; turn += tr / V
        prev_state = state
        tw_hist.append(tw)
    rets = pd.Series(vals, index=d.index[:n]).pct_change()
    rets.iloc[0] = vals[0] / (1.0 if w0 is None else np.sum(w0)) - 1
    out = dict(rets=rets, vals=pd.Series(vals, index=d.index[:n]), turnover=turn / (n / 12), events=events)
    if return_path: out["w"] = pd.DataFrame(tw_hist, index=d.index[:n], columns=ASSETS)
    return out

def metrics(rets, rf):
    rf = rf.reindex(rets.index)
    n = len(rets); wealth = (1 + rets).cumprod()
    cagr = wealth.iloc[-1] ** (12 / n) - 1
    vol = rets.std() * np.sqrt(12)
    ex = rets - rf
    sharpe = ex.mean() / rets.std() * np.sqrt(12)
    dn = np.sqrt((np.minimum(ex, 0) ** 2).mean()) * np.sqrt(12)
    sortino = ex.mean() * 12 / dn
    peak = wealth.cummax(); mdd = (wealth / peak - 1).min()
    return dict(CAGR=cagr, Vol=vol, Sharpe=sharpe, Sortino=sortino, MaxDD=mdd, Calmar=cagr / abs(mdd))
