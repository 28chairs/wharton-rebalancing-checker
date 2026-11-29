"""T4 12-month jump threshold: research 0.22 (log) vs PRD '>25%' = ln(1.25) = 0.2231 (Warren's report).
Runs every harness check (headline, full, IS, OOS, ETF, episodes, trades, rolling) under both and diffs.
  python3 sensitivity/t4_threshold.py  -> results/t4_threshold_compare.csv
"""
import os, sys, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import json
from harness import checks, adapters
from harness.adapters import ResearchAdapter
from harness.inputs import Inputs
inp = Inputs(); targets = json.load(open(os.path.join(ROOT, "reference_targets.json")))["targets"]
orig_cfg = adapters.research_cfg
def run_all(th):
    def cfg(p):
        c = orig_cfg(p)
        if c.get("t4"): c["t4"]["d12"] = th
        return c
    adapters.research_cfg = cfg
    ad = ResearchAdapter(); rep = {}
    rep.update(checks.full_period(ad, inp)); rep.update(checks.oos_etf(ad, inp)); rep.update(checks.episodes(ad, inp)); rep.update(checks.rolling(ad, inp, targets))
    for k in [k for k in rep if k.startswith("_")]: rep.pop(k)
    # T4 on/off months, full history, both T4-alone and combined
    for p in ("t4_optimized", "optimized"):
        for a, b, tag in (("1965-07", "2026-09", "full"), ("1996-01", "2026-09", "headline")):
            W = ad.run(inp, p, a, b)["weights"]; t = (W.GRO / W[["MOM", "QUAL", "GRO"]].sum(axis=1)) < 0.15 / 0.95
            ch = t.astype(int).diff().fillna(int(t.iloc[0]))
            rep[f"t4_dates.{p}.{tag}.on"] = ";".join(str(i) for i in ch[ch == 1].index)
            rep[f"t4_dates.{p}.{tag}.off"] = ";".join(str(i) for i in ch[ch == -1].index)
    adapters.research_cfg = orig_cfg
    return rep
A = run_all(0.22); B = run_all(math.log(1.25))
rows = []
for k in A:
    a, b = A[k], B.get(k)
    same = (a == b) if isinstance(a, str) else bool(abs(float(a) - float(b)) < 1e-12)
    rows.append(dict(id=k, d12_0p22=a, d12_ln1p25=b, identical=same))
df = pd.DataFrame(rows); df.to_csv(os.path.join(ROOT, "results", "t4_threshold_compare.csv"), index=False)
print("checked", len(df), "values; differing:", int((~df.identical).sum()))
print(df[~df.identical].to_string())
print(df[df.id.str.startswith("t4_dates")].to_string())
# Margin: smallest |D12 - threshold| in months where z>2 (how close any month came to flipping)
s = inp.sig; m = s[(s.RELPB_Z > 2)]
print("months with z>2:", len(m), "; D12 within [0.22, 0.2231]:", list(m.index[(m.RELPB_D12 > 0.22) & (m.RELPB_D12 <= math.log(1.25))].astype(str)))
print("closest D12 to the band among z>2 months:", m.RELPB_D12.sub(0.221).abs().sort_values().head(3).round(4).to_dict())
