from data import *; from engine import *; from configs import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
df = build_long(); sig = signals(df)
fig, ax = plt.subplots(3,1,figsize=(11,10),sharex=True,gridspec_kw=dict(height_ratios=[3,1.4,1]))
for lbl,c,col in [("Baseline (quarterly rebalance)",default_cfg(),"gray"),("Claire's original triggers",orig(),"tab:orange"),("Optimized triggers",opt(),"tab:blue")]:
    r=run(df,sig,c,"1965-07","2026-09",return_path=True); w=(1+r["rets"]).cumprod(); t=w.index.to_timestamp()
    ax[0].plot(t,w.values,label=lbl,color=col); ax[1].plot(t,(w/w.cummax()-1).values,color=col)
    if lbl.startswith("Opt"): ax[2].fill_between(t,r["w"]["CASH"].values,color=col,alpha=.5)
ax[0].set_yscale("log"); ax[0].legend(); ax[0].set_title("Section B proxy backtest, 1965-07 to 2026-09 (growth of $1, log scale)")
ax[1].set_ylabel("Drawdown"); ax[2].set_ylabel("SGOV weight\n(optimized)"); ax[2].axvline(pd.Timestamp("2000-01-01"),ls="--",color="k"); ax[0].axvline(pd.Timestamp("2000-01-01"),ls="--",color="k")
ax[0].text(pd.Timestamp("2000-06-01"),ax[0].get_ylim()[0]*1.5,"out-of-sample →")
plt.tight_layout(); plt.savefig("/workspace/wharton/trigger-backtest-chart.png",dpi=120)
