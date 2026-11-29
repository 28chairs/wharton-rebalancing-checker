from data import *; from engine import *
import itertools, json
df = build_long(); sig = signals(df)
P = {"IS":("1965-07","1999-12"),"OOS":("2000-01","2026-09"),"FULL":("1965-07","2026-09")}
def ev(cfg):
    row = {}
    for nm,(a,b) in P.items():
        r = run(df, sig, cfg, a, b); m = metrics(r["rets"], df["RF"])
        for k in ["CAGR","Vol","Sharpe","MaxDD","Calmar"]: row[f"{nm}_{k}"] = m[k]
        if nm == "FULL": row["turn"] = r["turnover"]; row["events"] = r["events"]
    return row
rows = []
base = ev(default_cfg()); base["name"]="BASE"; rows.append(base)
for th, fr, ex in itertools.product([0.075,0.10,0.125,0.15,0.20],[0.5,1.0],[0.02,0.05]):
    c = default_cfg(); c["t1"]=dict(mode="deploy",th=th,frac=fr,exit="dd",exit_dd=ex); r=ev(c); r["name"]=f"T1dep th{th} f{fr} exit{ex}"; rows.append(r)
for ex in [0.02,0.05]:
    c = default_cfg(); c["t1"]=dict(mode="deploy",scaled=(0.10,0.15),exit="dd",exit_dd=ex); r=ev(c); r["name"]=f"T1dep scaled10-15 exit{ex}"; rows.append(r)
for th, cash, ex in itertools.product([0.10,0.15,0.20],[0.25,0.50],["dd","sma"]):
    c = default_cfg(); c["t1"]=dict(mode="defend",th=th,def_cash=cash,exit=ex,exit_dd=0.05); r=ev(c); r["name"]=f"T1def th{th} cash{cash} exit{ex}"; rows.append(r)
for k, de, sh, ex in itertools.product([2,3,4],[0.0,0.015,0.03],[0.05,0.10,0.175,0.35],["k","hold"]):
    c = default_cfg(); c["t2"]=dict(k=k,delta=de,shift=sh,exit=ex,hold=6); r=ev(c); r["name"]=f"T2 k{k} d{de} s{sh} exit{ex}"; rows.append(r)
for sh in [0.10,0.175,0.35]:
    c = default_cfg(); c["t2"]=dict(dm=True,shift=sh); r=ev(c); r["name"]=f"T2DM bear24 s{sh}"; rows.append(r)
for z, d12, tr, ze in itertools.product([1.5,2.0,2.5],[None,0.22],[0.25,0.5],[0.5,1.0]):
    c = default_cfg(); c["t4"]=dict(z=z,d12=d12,trim=tr,zexit=ze); r=ev(c); r["name"]=f"T4 z{z} d12{d12} trim{tr} zexit{ze}"; rows.append(r)
out = pd.DataFrame(rows).set_index("name")
out.to_csv("sweep_results.csv")
pd.set_option("display.width",250); pd.set_option("display.max_rows",300)
cols=["IS_Sharpe","OOS_Sharpe","FULL_Sharpe","FULL_CAGR","FULL_Vol","FULL_MaxDD","OOS_MaxDD","IS_MaxDD","turn","events"]
print(out[cols].round(3).to_string())
