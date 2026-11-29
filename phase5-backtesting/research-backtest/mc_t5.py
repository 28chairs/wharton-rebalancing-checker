from data import *
rng = np.random.default_rng(2028)
idx = pd.period_range("2007-07", "2026-09", freq="M")
Y = yr.reindex(idx)
def splice(primary, proxy, start):
    s = Y[proxy].copy(); m = idx >= pd.Period(start, "M"); s[m] = Y[primary][m]; return s
A = pd.DataFrame({"NVDA": Y["NVDA"], "V": splice("V", "SPY", "2008-04"), "KO": Y["KO"],
    "SCHD": splice("SCHD", "VYM", "2011-11"), "SCHY": splice("SCHY", "IDV", "2021-05"),
    "VIG": Y["VIG"], "VO": Y["VO"], "SGOV": splice("SGOV", "BIL", "2020-07")})
AW = np.array([.05,.05,.05,.25,.10,.15,.30,.05])
df = build_long().reindex(idx)
B = df[["MOM","QUAL","GRO","CASH"]]
assert not A.isna().any().any() and not B.isna().any().any()
rA = (A.values * AW).sum(1)            # monthly-rebalanced Section A
BASEW = np.array([.35,.40,.20,.05]); ENDW = np.array([.10,.50,.05,.35])
def bw(m):  # B month 0..59 ; glide start month 33
    a = min(1, max(0, (m - 33) / 27)); return (1 - a) * BASEW + a * ENDW
R_by_y = {y: sum(50000 / (1 + y) ** k for k in range(10)) for y in (0.02, 0.025, 0.03)}
L = lambda yrs: 300000 * 1.07 ** yrs
N = 10000; BL = 12; nm = len(idx)
def paths(haircut=0.0):
    out = []
    eqA = np.array([1,1,1,1,1,1,1,0.0]); eqB = np.array([1,1,1,0.0])
    a_ret = ((A.values - haircut * eqA) * AW).sum(1); b_ret = B.values - haircut * eqB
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
                # earmark sits in cash; rest follows B weights
                Bv_rest = Bv - E
                Bv_rest *= 1 + (b_ret[seq[m]] * bw(bm)).sum(); E *= 1 + b_ret[seq[m], 3]
                Bv = Bv_rest + E
                if earmark and (m + 1) % 12 == 0 and m + 1 < 72:      # annual check at start of 2029..2032
                    yrs_left = (72 - (m + 1)) / 12; t = (m + 1) / 12
                    FR = Av / L(t); proj = Av * (1 + g) ** yrs_left; short = max(0, R - proj)
                    E = min(cap * Bv, short / 1.025 ** yrs_left) if (FR < 0.95 and short > 0) else 0.0
        H = max(0, R - Av); T = min(H, Bv)
        res.append((Av, Bv, H, T, Av + T >= R - 1e-6, max(0, Bv - T) + max(0, Av - R)))
    return pd.DataFrame(res, columns=["A", "B", "H", "T", "funded", "C"])
rows = []
for hc_lbl, hc in [("historical 2007-07..2026-09 bootstrap", 0.0), ("haircut: equity returns -3%/yr", 0.0025)]:
    a_ret, b_ret, seqs = paths(hc)
    for y, R in R_by_y.items():
        for lbl, em in [("no earmark (transfer at 2033 only)", False), ("T5 earmark (FR<0.95 & projected shortfall)", True)]:
            r = sim(a_ret, b_ret, seqs, R, em)
            rows.append(dict(scenario=hc_lbl, reserve_yield=y, reserve=round(R), policy=lbl,
                P_A_alone=(r.A >= R).mean(), P_funded_with_B=r.funded.mean(), P_B_needed=(r.H > 0).mean(),
                median_H_if_needed=r.H[r.H > 0].median() if (r.H > 0).any() else 0,
                A_P5=r.A.quantile(.05), A_median=r.A.median(), B_P5=r.B.quantile(.05), B_median=r.B.median(),
                C_P10=r.C.quantile(.10), C_P25=r.C.quantile(.25), C_median=r.C.median(), C_P75=r.C.quantile(.75)))
out = pd.DataFrame(rows); out.to_csv("results_t5_mc.csv", index=False)
pd.set_option("display.width", 300); print(out.round(3).to_string())
# Historical stress path: A starts 2007-07 (just before GFC), B starts 12 months later
Av, Bv = 300000.0, 150000.0
for m in range(72):
    Av *= 1 + rA[m]
    if m >= 12: Bv *= 1 + (B.values[m] * bw(m - 12)).sum()
print("STRESS (A from 2007-07, B from 2008-07, 72 mo):", round(Av), round(Bv), "end", idx[71])
print("A historical CAGR full sample", round((1 + pd.Series(rA)).prod() ** (12 / nm) - 1, 4))
