from load import *
fac, mom6, op6, ind, nfirm, fsize, beme, yf = load_all()
yr = monthly_ret(yf)
END_FF = fac.index[-1]

def build_long():
    """Spliced monthly returns for Section B sleeves + benchmark + signals."""
    idx = pd.period_range("1963-07", END_FF, freq="M")
    rf = fac["RF"].reindex(idx)
    mkt_ff = (fac["Mkt-RF"] + fac["RF"]).reindex(idx)
    df = pd.DataFrame(index=idx)
    # Momentum sleeve: French BIG HiPRIOR -> SPMO from 2015-11
    df["MOM"] = mom6["BIG HiPRIOR"].reindex(idx)
    m = idx >= pd.Period("2015-11", "M"); df.loc[m, "MOM"] = yr["SPMO"].reindex(idx)[m]
    # Quality sleeve: French BIG HiOP -> QUAL from 2013-08
    df["QUAL"] = op6["BIG HiOP"].reindex(idx)
    m = idx >= pd.Period("2013-08", "M"); df.loc[m, "QUAL"] = yr["QUAL"].reindex(idx)[m]
    # Growth sleeve: French BusEq (tech industry, VW) -> QQQ from 1999-04
    df["GRO"] = ind["BusEq"].reindex(idx)
    m = idx >= pd.Period("1999-04", "M"); df.loc[m, "GRO"] = yr["QQQ"].reindex(idx)[m]
    # Cash: French RF (1m T-bill) -> BIL 2007-07 -> SGOV 2020-07
    df["CASH"] = rf
    m = idx >= pd.Period("2007-07", "M"); df.loc[m, "CASH"] = yr["BIL"].reindex(idx)[m]
    m = idx >= pd.Period("2020-07", "M"); df.loc[m, "CASH"] = yr["SGOV"].reindex(idx)[m]
    # Benchmark S&P 500 total return: French market -> SPY from 1993-03
    df["MKT"] = mkt_ff
    m = idx >= pd.Period("1993-03", "M"); df.loc[m, "MKT"] = yr["SPY"].reindex(idx)[m]
    df["RF"] = rf
    return df

def signals(df):
    s = pd.DataFrame(index=df.index)
    g = yf["^GSPC"].dropna()
    dd_d = 1 - g / g.rolling(252, min_periods=200).max()
    me = dd_d.resample("ME").last(); me.index = me.index.to_period("M")
    s["DD"] = me.reindex(df.index)
    gm = g.resample("ME").last(); gm.index = gm.index.to_period("M")
    s["SPX"] = gm.reindex(df.index)
    s["SMA10"] = gm.rolling(10).mean().reindex(df.index)
    s["X"] = df["MOM"] - df["MKT"]
    s["MKT24"] = (1 + df["MKT"]).rolling(24).apply(np.prod, raw=True) - 1
    # Tech relative price-to-book (BusEq vs whole market), annual BE/ME, price-updated monthly
    me_ind = (nfirm * fsize)
    rel = {}
    rel_ret = (1 + ind["BusEq"]) / (1 + (fac["Mkt-RF"] + fac["RF"]) )
    for y in beme.index:
        if y < 1930: continue
        dec = pd.Period(f"{y-1}-12", "M")
        if dec not in me_ind.index: continue
        ME = me_ind.loc[dec]; BE = beme.loc[y] * ME
        pb_mkt = ME.sum() / BE.sum(); pb_t = 1 / beme.loc[y, "BusEq"]
        rel[y] = np.log(pb_t / pb_mkt)
    rel = pd.Series(rel)
    out = pd.Series(index=ind.index, dtype=float)
    for p in ind.index:
        y = p.year if p.month >= 7 else p.year - 1   # value labeled y is known from July of y
        if y not in rel.index: continue
        start = pd.Period(f"{y}-01", "M")
        cum = np.log(rel_ret.loc[start:p]).sum()      # relative price move since Dec y-1
        out[p] = rel[y] + cum
    s["RELPB"] = out.reindex(df.index)
    full = out.dropna()
    z = (full - full.rolling(120, min_periods=60).mean()) / full.rolling(120, min_periods=60).std()
    s["RELPB_Z"] = z.reindex(df.index)
    s["RELPB_D12"] = full.diff(12).reindex(df.index)
    return s

if __name__ == "__main__":
    df = build_long(); s = signals(df)
    print(df.describe().T[["count","mean","std"]]); print(s.dropna().head(2)); print(s.tail(3))
    # proxy tracking in overlap
    for a, b, p in [("BIG HiPRIOR", "SPMO", mom6), ("BIG HiPRIOR", "MTUM", mom6), ("BIG HiOP", "QUAL", op6)]:
        j = pd.concat([p[a], yr[b]], axis=1).dropna()
        print(a, b, j.index[0], j.index[-1], "corr", round(j.corr().iloc[0,1],3), "ann mean", (j.mean()*12).round(4).tolist(), "vol", (j.std()*12**.5).round(4).tolist())
    j = pd.concat([ind["BusEq"], yr["QQQ"]], axis=1).dropna(); print("BusEq/QQQ corr", round(j.corr().iloc[0,1],3), (j.mean()*12).round(4).tolist(), (j.std()*12**.5).round(4).tolist())
    j = pd.concat([fac["Mkt-RF"]+fac["RF"], yr["SPY"]], axis=1).dropna(); print("Mkt/SPY corr", round(j.corr().iloc[0,1],4))
