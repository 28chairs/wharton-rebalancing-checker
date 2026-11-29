from data import *; from engine import *; from configs import *
df = build_long(); sig = signals(df)
g = yf["^GSPC"].dropna(); irx = yf["^IRX"].dropna()
umd = ff_section("F-F_Momentum_Factor.csv", ",Mom", 0) if False else None
lines = open(f"{D}/F-F_Momentum_Factor.csv").read().splitlines()
i = next(k for k,l in enumerate(lines) if l.startswith(",Mom")); rows=[]
for l in lines[i+1:]:
    if not l.strip() or not l.strip()[0].isdigit(): break
    rows.append(l)
umd = pd.read_csv(io.StringIO(lines[i]+"\n"+"\n".join(rows)), index_col=0)["Mom"]/100
umd.index = pd.PeriodIndex([f"{str(s)[:4]}-{str(s)[4:]}" for s in umd.index], freq="M")
EP = {"1973-74 bear":("1973-01-01","1974-12-31"),"1987 crash":("1987-08-01","1987-12-31"),
      "Dot-com bust":("2000-03-01","2002-12-31"),"GFC":("2007-10-01","2009-03-31"),"COVID":("2020-02-01","2020-04-30"),
      "2022 rate shock":("2022-01-01","2022-12-31"),"2018 Q4":("2018-09-01","2018-12-31"),"2025 tariff shock":("2025-02-01","2025-05-31")}
def ptt(s):
    pk = s.idxmax(); tr = s.loc[pk:].idxmin(); return pk, tr, s[tr]/s[pk]-1
r = run(df, sig, opt(), "1965-07","2026-09", return_path=True); W = r["w"]
out=[]
for nm,(a,b) in EP.items():
    s = g.loc[a:b]; pk,tr,dd = ptt(s)
    pm, tm = pd.Period(pk,"M"), pd.Period(tr,"M")
    seg = lambda c: (1+df[c].loc[pm+1:tm]).prod()-1 if tm>pm else np.nan
    defm = W.loc[pm:tm+14,"CASH"]; on = defm[defm>0.06]
    ir = irx.loc[:pk].iloc[-1], irx.loc[:tr].iloc[-1]
    # month-end DD first crossing 10%
    ddm = sig["DD"].loc[pm:tm]; first10 = ddm[ddm>=0.10].index.min() if (ddm>=0.10).any() else None
    out.append(dict(episode=nm, SPX_peak=pk.date(), SPX_trough=tr.date(), SPX_price_ptt=dd, months=(tm-pm).n,
        MOM_proxy=seg("MOM"), QUAL_proxy=seg("QUAL"), GRO_proxy=seg("GRO"), MKT_TR=seg("MKT"), UMD=(1+umd.loc[pm+1:tm]).prod()-1 if tm>pm else np.nan,
        TBILL_3m_at_peak=ir[0], TBILL_3m_at_trough=ir[1], first_monthend_DD10=str(first10),
        T1_def_on=str(on.index.min()) if len(on) else "never", T1_def_off=str(W.loc[on.index.min():,"CASH"][W.loc[on.index.min():,"CASH"]<=0.06].index.min()) if len(on) else "-"))
pd.set_option("display.width",300); o=pd.DataFrame(out); o.to_csv("research_episodes.csv",index=False); print(o.round(3).to_string())
# momentum crashes: worst UMD months & worst UMD drawdowns since 1927
print("worst UMD months:", umd.nsmallest(8).round(3).to_dict())
w = (1+umd).cumprod(); dd = w/w.cummax()-1
# distinct drawdown troughs
res=[]; d=dd.copy()
for _ in range(6):
    t=d.idxmin(); v=d[t]; pk=w.loc[:t].idxmax(); res.append((str(pk),str(t),round(v,3)))
    rec = dd.loc[t:]; rr = rec[rec>-0.0001]; end = rr.index[0] if len(rr) else dd.index[-1]
    d.loc[pk:end]=0
print("worst UMD drawdowns (peak,trough,dd):", res)
# MOM proxy vs MKT in 2009 crash months and 2020-11 rotation, 2016
for a,b in [("2009-03","2009-05"),("2020-11","2021-03"),("2016-01","2016-12"),("2022-01","2022-12"),("2024-07","2024-08")]:
    x=df.loc[a:b]; print(a,b,"MOM",round((1+x.MOM).prod()-1,3),"MKT",round((1+x.MKT).prod()-1,3),"QUAL",round((1+x.QUAL).prod()-1,3),"UMD",round((1+umd.loc[a:b]).prod()-1,3))
# T2 signal hit-rate: after 3 neg months, next 6m MOM-QUAL
X=sig["X"]; neg=(X<0).rolling(3).sum()==3; fwd=(df.MOM-df.QUAL).rolling(6).sum().shift(-6)
print("T2 signals:", int(neg.sum()), "mean next-6m MOM-QUAL after signal", round(fwd[neg].mean(),4), "unconditional", round(fwd.mean(),4), "share signal followed by MOM<QUAL", round((fwd[neg]<0).mean(),3))
# MOM, QUAL proxy full-sample stats
for c in ["MOM","QUAL","GRO","MKT"]:
    x=df[c].loc["1965-07":]; print(c, "CAGR",round((1+x).prod()**(12/len(x))-1,4),"vol",round(x.std()*12**.5,4))
print("corr MOM/QUAL", round(df.MOM.corr(df.QUAL),3))
# T4 current status
print(sig[["RELPB","RELPB_Z","RELPB_D12"]].tail(1))
# T1 after DD>=10% month-end: next-12m S&P TR when below vs above SMA
dd=sig["DD"]; f12=(1+df.MKT).rolling(12).apply(np.prod,raw=True).shift(-12)-1
for lo,hi in [(0,0.10),(0.10,0.15),(0.15,0.20),(0.20,1)]:
    m=(dd>=lo)&(dd<hi); print(f"DD {lo}-{hi}: n={int(m.sum())} next12m mkt mean {f12[m].mean():.3f} P(neg) {(f12[m]<0).mean():.2f}")
