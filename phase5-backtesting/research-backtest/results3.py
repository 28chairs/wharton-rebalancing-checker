from data import *; from engine import *; from configs import *
df = build_long(); sig = signals(df)
GW = {"MSFT":3,"AVGO":2.5,"TSM":2.5,"ANET":2,"ADBE":2.5,"NWSA":1.5,"ADSK":1.5,"SHOP":1.5,"FIG":1,"SCHL":1,"DUOL":1}
idx = pd.period_range("2015-11","2026-09",freq="M")
R = yr[list(GW)].reindex(idx)
w = pd.DataFrame([GW]*len(idx), index=idx).where(R.notna())
basket = (R.fillna(0)*w).sum(axis=1)/w.sum(axis=1)
d2 = df.loc[idx].copy(); d2["GRO"] = basket
j = pd.concat([basket, yr["QQQ"].reindex(idx)],axis=1).dropna()
print("basket vs QQQ corr", round(j.corr().iloc[0,1],3), "ann ret", (j.mean()*12).round(3).tolist(), "vol", (j.std()*12**.5).round(3).tolist())
rows=[]
for gname, data in [("growth=QQQ proxy", df), ("growth=actual 11-name basket", d2)]:
    for cn, c in [("Baseline", default_cfg()), ("Combined original", orig()), ("Combined optimized", opt())]:
        r = run(data, sig, c, "2015-11","2026-09"); m = metrics(r["rets"], df["RF"])
        rows.append(dict(sleeve=gname, config=cn, **m, turnover=r["turnover"], events=r["events"]))
out=pd.DataFrame(rows); out.to_csv("results_etf_era.csv", index=False); print(out.round(3).to_string())
