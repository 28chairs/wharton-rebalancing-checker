from data import *; from engine import *
import itertools
df = build_long(); sig = signals(df)
P = {"IS":("1965-07","1999-12"),"OOS":("2000-01","2026-09"),"FULL":("1965-07","2026-09")}
def ev(cfg):
    row = {}
    for nm,(a,b) in P.items():
        r = run(df, sig, cfg, a, b); m = metrics(r["rets"], df["RF"])
        for k in ["CAGR","Sharpe","MaxDD"]: row[f"{nm}_{k}"] = m[k]
        if nm == "FULL": row["Vol"]=m["Vol"]; row["turn"] = r["turnover"]; row["events"] = r["events"]
    return row
rows=[]
for th, cash, es in itertools.product([0.075,0.10,0.125,0.15,0.20],[0.25,0.35,0.50,0.65],[False,True]):
    c = default_cfg(); c["t1"]=dict(mode="defend",th=th,def_cash=cash,exit="sma",entry_sma=es); r=ev(c); r["name"]=f"T1def th{th} cash{cash} sma-exit entrySMA{es}"; rows.append(r)
out=pd.DataFrame(rows).set_index("name"); out.to_csv("sweep_t1def.csv")
pd.set_option("display.width",250); print(out.round(3).to_string())
# event logs
def log(cfg, label):
    r = run(df, sig, cfg, "1965-07","2026-09", return_path=True); w=r["w"]
    ch = w.diff().abs().sum(axis=1) > 1e-9
    print(label); print(w[ch].round(3).to_string())
c=default_cfg(); c["t4"]=dict(z=2.0,d12=0.22,trim=0.5,zexit=0.5); log(c,"T4 events")
