from data import *; from engine import *
df = build_long(); sig = signals(df)
P = {"IS":("1965-07","1999-12"),"OOS":("2000-01","2026-09"),"FULL":("1965-07","2026-09")}
for tiers in [[(0.10,0.35),(0.15,0.50)],[(0.10,0.25),(0.15,0.50)],[(0.10,0.35),(0.20,0.50)],[(0.10,0.50)],[(0.10,0.35)]]:
    c=default_cfg(); c["t1"]=dict(mode="defend",tiers=tiers,exit="sma")
    row=[]
    for nm,(a,b) in P.items():
        r=run(df,sig,c,a,b); m=metrics(r["rets"],df["RF"]); row.append(f"{nm}: CAGR {m['CAGR']:.3f} Sh {m['Sharpe']:.3f} MDD {m['MaxDD']:.3f}")
    print(tiers, " | ".join(row), "turn", round(r["turnover"],2), "events", r["events"])
