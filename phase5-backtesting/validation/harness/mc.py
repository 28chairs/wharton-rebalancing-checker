"""Trigger 5 Monte Carlo coverage (behavioral copy of research mc_t5.py, parameterized).

The implementation-specific pieces are injected through the adapter:
  adapter.glide_weights(m) -> Section B weights in month m (T6 glide, Phase 3)
  adapter.t5_transfer(A, B, R) -> January-2033 transfer (T5, Phase 3)
Everything else (Section A proxies, 12-month block bootstrap, seed 2028, path order) is
identical to the research so results are comparable path-for-path.
The 'early earmark' policy is research-only (rejected in the docs); it is replayed with
the research earmark rule for completeness.
"""
import numpy as np, pandas as pd
from .research_env import load

def run_mc(adapter, inputs, N=10000, BL=12, seed=2028):
    data, _, _ = load()
    yr = inputs.yr
    rng = np.random.default_rng(seed)
    idx = pd.period_range("2007-07", "2026-09", freq="M")
    Y = yr.reindex(idx)
    def splice(primary, proxy, start):
        s = Y[proxy].copy(); m = idx >= pd.Period(start, "M"); s[m] = Y[primary][m]; return s
    A = pd.DataFrame({"NVDA": Y["NVDA"], "V": splice("V", "SPY", "2008-04"), "KO": Y["KO"],
        "SCHD": splice("SCHD", "VYM", "2011-11"), "SCHY": splice("SCHY", "IDV", "2021-05"),
        "VIG": Y["VIG"], "VO": Y["VO"], "SGOV": splice("SGOV", "BIL", "2020-07")})
    AW = np.array([.05, .05, .05, .25, .10, .15, .30, .05])
    B = inputs.df.reindex(idx)[["MOM", "QUAL", "GRO", "CASH"]]
    assert not A.isna().any().any() and not B.isna().any().any()
    rA = (A.values * AW).sum(1)
    BW = np.array([adapter.glide_weights(m) for m in range(60)])
    R_by_y = {y: sum(50000 / (1 + y) ** k for k in range(10)) for y in (0.02, 0.025, 0.03)}
    L = lambda yrs: 300000 * 1.07 ** yrs
    nm = len(idx)
    def paths(haircut):
        eqA = np.array([1, 1, 1, 1, 1, 1, 1, 0.0]); eqB = np.array([1, 1, 1, 0.0])
        a_ret = ((A.values - haircut * eqA) * AW).sum(1); b_ret = B.values - haircut * eqB
        out = []
        for _ in range(N):
            seq = []
            while len(seq) < 72:
                s = rng.integers(0, nm - BL + 1); seq += list(range(s, s + BL))
            out.append(np.array(seq[:72]))
        return a_ret, b_ret, out
    def sim(a_ret, b_ret, seqs, R, earmark, cap=0.5, g=0.05):
        res = []
        for seq in seqs:
            Av = 300000.0; Bv = 150000.0; E = 0.0
            for m in range(72):
                Av *= 1 + a_ret[seq[m]]
                if m >= 12:
                    bm = m - 12
                    Bv_rest = Bv - E
                    Bv_rest *= 1 + (b_ret[seq[m]] * BW[bm]).sum(); E *= 1 + b_ret[seq[m], 3]
                    Bv = Bv_rest + E
                    if earmark and (m + 1) % 12 == 0 and m + 1 < 72:
                        yrs_left = (72 - (m + 1)) / 12; t = (m + 1) / 12
                        FR = Av / L(t); proj = Av * (1 + g) ** yrs_left; short = max(0, R - proj)
                        E = min(cap * Bv, short / 1.025 ** yrs_left) if (FR < 0.95 and short > 0) else 0.0
            T = adapter.t5_transfer(Av, Bv, R)
            assert -1e-9 <= T <= Bv + 1e-6, "transfer must be within [0, B]"
            res.append((Av, Bv, T, Av + T >= R - 1e-6, max(0, Bv - T) + max(0, Av - R)))
        return pd.DataFrame(res, columns=["A", "B", "T", "funded", "C"])
    rows = {}
    for hc_lbl, hc in [("historical", 0.0), ("haircut", 0.0025)]:
        a_ret, b_ret, seqs = paths(hc)
        for y, R in R_by_y.items():
            for pol, em in [("transfer_2033", False), ("earmark", True)]:
                r = sim(a_ret, b_ret, seqs, R, em)
                k = f"t5_mc.{hc_lbl}.y{y}.{pol}"
                rows[k + ".reserve"] = R
                rows[k + ".P_A_alone"] = (r.A >= R).mean()
                rows[k + ".P_funded_with_B"] = r.funded.mean()
                rows[k + ".C_P10"] = r.C.quantile(.10)
                rows[k + ".C_median"] = r.C.median()
    Av, Bv = 300000.0, 150000.0
    for m in range(72):
        Av *= 1 + rA[m]
        if m >= 12: Bv *= 1 + (B.values[m] * BW[m - 12]).sum()
    rows["t5_mc.stress.A_2013"] = Av; rows["t5_mc.stress.B_2013"] = Bv
    return rows
