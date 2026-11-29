from data import *; from engine import *; from configs import *
df = build_long(); sig = signals(df)
ENDS = {"none": None, "E1 15/55/10/20 (v4 example)": [0.15,0.55,0.10,0.20],
        "E2 10/50/5/35 (cash-heavy)": [0.10,0.50,0.05,0.35], "E3 20/60/10/10 (equity-heavy)": [0.20,0.60,0.10,0.10]}
STARTS = {"2030.0 (month 24)":24, "2030.75 (month 33)":33, "2031.0 (month 36)":36}
def glide_fn(end, sm):
    end = np.array(end)
    def g(i):
        a = min(1.0, max(0.0, (i - sm) / (60 - sm)))
        return (1 - a) * BASE + a * end
    return g
starts = [p for p in df.index if p >= pd.Period("1965-07","M") and p + 60 <= df.index[-1]]
rows = []
def window_stats(cfg_maker, label):
    tw, seg = [], []
    for st in starts:
        cfg = cfg_maker()
        r = run(df, sig, cfg, st, None, months=60)
        v = r["vals"].values  # value after each month, starting from 1.0
        tw.append(v[-1]); seg.append(v[-1] / v[35])   # 2031->2033 segment (last 24 months)
    tw = np.array(tw) * 150000; seg = np.array(seg)
    q = np.percentile(tw, [5, 25, 50, 75, 95])
    return dict(policy=label, n_windows=len(tw), P5=q[0], P25=q[1], Median=q[2], P75=q[3], P95=q[4], Mean=tw.mean(),
                P_loss=(tw < 150000).mean(), worst=tw.min(), CVaR5=tw[tw <= q[0]].mean(),
                seg31_33_P5=np.percentile(seg,5)-1, seg31_33_IQR=np.percentile(seg,75)-np.percentile(seg,25))
for trig in ["no triggers", "optimized T1+T2+T4"]:
    for en, end in ENDS.items():
        for sn, sm in (STARTS.items() if end else [("-", None)]):
            def mk(end=end, sm=sm, trig=trig):
                c = opt() if trig != "no triggers" else default_cfg()
                if end: c["glide"] = glide_fn(end, sm)
                return c
            rows.append(dict(triggers=trig, glide_end=en, glide_start=sn, **window_stats(mk, "")))
out = pd.DataFrame(rows).drop(columns="policy"); out.to_csv("results_glide.csv", index=False)
pd.set_option("display.width",300)
fmt = out.copy()
for c in ["P5","P25","Median","P75","P95","Mean","worst","CVaR5"]: fmt[c] = (fmt[c]/1000).round(1)
print(fmt.round(3).to_string())
