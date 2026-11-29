from data import *; from engine import *
df = build_long(); sig = signals(df)
for nm,(a,b) in {"FULL":("1965-07","2026-09"),"IS":("1965-07","1999-12"),"OOS":("2000-01","2026-09")}.items():
    r = run(df, sig, default_cfg(), a, b)
    print(nm, {k: round(v,4) for k,v in metrics(r["rets"], df["RF"]).items()}, round(r["turnover"],3))
print(sig.loc["1998-01":"2001-06","RELPB_Z"].round(2).to_string())
