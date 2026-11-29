"""Spec-interpretation probes: how far do plausible Phase 2-4 readings of the PRD move the
headline numbers? (Research engine with one rule changed at a time. Not targets.)

  python3 sensitivity/probes.py  -> results/sensitivity.csv
"""
import os, sys, types
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from harness.research_env import load, SNAP
from harness.inputs import Inputs
from harness.replay import metrics, glide_fn, BASE
data, engine, configs = load(); inp = Inputs()

def engine_variant(old, new):
    src = open(os.path.join(SNAP, "engine.py")).read(); assert old in src, old
    m = types.ModuleType("engine_variant"); exec(src.replace(old, new), m.__dict__); return m

def full(eng, cfg, a, b):
    r = eng.run(inp.df, inp.sig, cfg, a, b); m = metrics(r["rets"], inp.df["RF"]); m["turnover"] = r["turnover"]; m["events"] = r["events"]; return m

rows = []
def probe(name, eng, cfg):
    for per, (a, b) in {"FULL": ("1965-07", "2026-09"), "OOS": ("2000-01", "2026-09")}.items():
        rows.append(dict(probe=name, period=per, **full(eng, cfg, a, b)))

probe("research optimized (reference)", engine, configs.opt())
c = configs.opt(); c["t4"]["d12"] = float(np.log(1.25)); probe("T4 12-mo jump read literally as >25% (log 0.2231 vs research 0.22 = +24.6%)", engine, c)
c = configs.opt(); c["t4"]["d12"] = 0.25; probe("T4 jump coded as log-diff > 0.25 (= +28.4%)", engine, c)
deesc = engine_variant("if t1_on: t1_maxdd = max(t1_maxdd, dd)", "if t1_on: t1_maxdd = dd")
probe("T1 de-escalates 50%->35% when DD recovers below 15% (research: stays 50% until SMA exit)", deesc, configs.opt())
noexit_same_month = engine_variant(
    "                if (ex == \"dd\" and dd < t1.get(\"exit_dd\", 0.05)) or (ex == \"sma\" and SPX[i] > SMA[i]):",
    "                if t1_maxdd_prev_on and ((ex == \"dd\" and dd < t1.get(\"exit_dd\", 0.05)) or (ex == \"sma\" and SPX[i] > SMA[i])):")
# (entry month cannot also be an exit month) -- needs the previous-on flag
src_patch = ("        if t1 and not np.isnan(DD[i]):\n            dd = DD[i]\n",
             "        t1_maxdd_prev_on = t1_on\n        if t1 and not np.isnan(DD[i]):\n            dd = DD[i]\n")
src = open(os.path.join(SNAP, "engine.py")).read().replace(*src_patch).replace(
    "                if (ex == \"dd\" and dd < t1.get(\"exit_dd\", 0.05)) or (ex == \"sma\" and SPX[i] > SMA[i]):",
    "                if t1_maxdd_prev_on and ((ex == \"dd\" and dd < t1.get(\"exit_dd\", 0.05)) or (ex == \"sma\" and SPX[i] > SMA[i])):")
m2 = types.ModuleType("e2"); exec(src, m2.__dict__)
probe("T1 entry month is never also an exit month (research: enters and exits same month if S&P > 10-mo MA)", m2, configs.opt())
c = configs.opt(); c["t2"]["delta"] = 0.0; probe("T2 without the 1.5% cumulative-shortfall filter", engine, c)
df = pd.DataFrame(rows); df.to_csv(os.path.join(ROOT, "results", "sensitivity.csv"), index=False)

# T6: research monthly-linear glide vs PRD 'linear quarterly step' (9 quarterly steps, Q4 2030 .. Q4 2032)
END = np.array([0.10, 0.50, 0.05, 0.35])
def qstep(i):
    k = 0 if i < 33 else min(9, (i - 33) // 3 + 1); a = k / 9; return (1 - a) * BASE + a * END
idx = inp.df.index; starts = [p for p in idx if p >= pd.Period("1965-07", "M") and p + 60 <= idx[-1]]
g = []
for nm, gf in [("research monthly-linear glide (start m33, end m60)", glide_fn(END, 33, 60)), ("PRD quarterly step (k/9 at each quarter from Q4 2030)", qstep)]:
    tw, seg = [], []
    for st in starts:
        c = configs.opt(); c["glide"] = gf
        v = engine.run(inp.df, inp.sig, c, st, None, months=60)["vals"].values; tw.append(v[-1]); seg.append(v[-1] / v[35])
    tw = np.array(tw) * 150000; seg = np.array(seg)
    g.append(dict(probe=nm, P5=np.percentile(tw, 5), Median=np.median(tw), Mean=tw.mean(), P95=np.percentile(tw, 95), P_loss=(tw < 150000).mean(),
                  seg_P5=np.percentile(seg, 5) - 1, seg_IQR=np.percentile(seg, 75) - np.percentile(seg, 25)))
gdf = pd.DataFrame(g); gdf.to_csv(os.path.join(ROOT, "results", "sensitivity_glide.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print(df.round(4).to_string()); print(gdf.round(4).to_string())
