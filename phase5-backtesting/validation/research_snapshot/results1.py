from data import *; from engine import *; from configs import *
df = build_long(); sig = signals(df)
P = {"FULL 1965-07..2026-09":("1965-07","2026-09"),"IS 1965-07..1999-12":("1965-07","1999-12"),"OOS 2000-01..2026-09":("2000-01","2026-09")}
C = {"Baseline (quarterly rebalance only)": default_cfg(),
     "T1 original (deploy SGOV, scaled 10-15%)": orig("t1"), "T1 optimized (defensive tiers + SMA re-entry)": opt("t1"),
     "T2 original (3 mo, shift 17.5 pts, exit on reversal)": orig("t2"), "T2 optimized (3 mo + 1.5% cum, 10 pts, 6-mo hold)": opt("t2"),
     "T4 original (z>2, trim 50%, exit z<1)": orig("t4"), "T4 optimized (z>2 & +25% rel. multiple, trim 50%, exit z<0.5)": opt("t4"),
     "Combined original (T1+T2+T4)": orig(), "Combined optimized (T1+T2+T4)": opt()}
rows=[]
for cn,c in C.items():
    for pn,(a,b) in P.items():
        r=run(df,sig,c,a,b); m=metrics(r["rets"],df["RF"])
        rows.append(dict(config=cn, period=pn, **m, turnover=r["turnover"], trig_events=r["events"]))
out=pd.DataFrame(rows); out.to_csv("results_main.csv", index=False)
pd.set_option("display.width",250); pd.set_option("display.max_colwidth",70)
print(out.round(3).to_string())
# Episodes
E = {"1973-74 bear (1973-01..1974-09)":("1973-01","1974-09"),"1987 crash (1987-09..1987-12)":("1987-09","1987-12"),
     "Dot-com bust (2000-04..2002-09)":("2000-04","2002-09"),"GFC (2007-11..2009-02)":("2007-11","2009-02"),
     "2009 momentum crash (2009-03..2009-12)":("2009-03","2009-12"),"COVID crash+rebound (2020-02..2020-12)":("2020-02","2020-12"),
     "2022 rate shock (2022-01..2022-12)":("2022-01","2022-12"),"2016 momentum slump (2016-01..2016-12)":("2016-01","2016-12"),
     "2018 Q4 selloff (2018-10..2019-06)":("2018-10","2019-06"), "2025 tariff shock (2025-02..2025-09)":("2025-02","2025-09")}
ep=[]
runs={cn:run(df,sig,C[cn],"1965-07","2026-09") for cn in ["Baseline (quarterly rebalance only)","Combined original (T1+T2+T4)","Combined optimized (T1+T2+T4)","T1 optimized (defensive tiers + SMA re-entry)"]}
for en,(a,b) in E.items():
    row={"episode":en, "S&P500 TR": (1+df["MKT"].loc[a:b]).prod()-1}
    for cn,r in runs.items():
        rr=r["rets"].loc[a:b]; w=(1+rr).cumprod()
        row[cn]=w.iloc[-1]-1
        row[cn+" | worst DD"]=(w/np.maximum.accumulate(np.r_[1.0,w.values])[1:]-1).min()
    ep.append(row)
ep=pd.DataFrame(ep); ep.to_csv("results_episodes.csv", index=False)
print(ep.round(3).T.to_string())
