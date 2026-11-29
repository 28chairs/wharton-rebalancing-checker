"""Lock Phase 5 reference targets from the research documents (never invented).

Every target carries {file, line, quote}. The script re-opens the doc and asserts the
quote is literally present on that line, so a typo in this file fails loudly.
Markdown tables (3a, 3c, 3d, 3e) are parsed straight from the doc; episode facts in
prose are entered by hand with their quote. Research CSV values (full precision) are
attached where a matching row exists, as an informational "csv" tier.

Run:  python3 build_targets.py      -> writes reference_targets.json
"""
import json, re, os, sys
import pandas as pd

W = "/workspace/wharton"
OT = "optimized-triggers.md"; MR = "trigger-market-research.md"; PRD = "rebalancing-checker-prd.md"
DOCS = {f: open(os.path.join(W, f), encoding="utf-8").read().splitlines() for f in (OT, MR, PRD)}
CSV = os.path.join(W, "backtest")

def num(s):
    """'12.5%' -> (0.125, 0.0005); '0.62' -> (0.62, 0.005); '\\$152.3k' -> (152300, 50); '\\$392,120' -> (392120, 0.5)"""
    s = s.replace("**", "").replace("\\", "").replace("−", "-").replace("–", "-").strip()
    m = re.fullmatch(r"\$(-?[\d.]+)k", s)
    if m:
        dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        return float(m.group(1)) * 1000, 0.5 * 10 ** (3 - dec)
    m = re.fullmatch(r"\$(-?[\d,]+)", s)
    if m:
        v = float(m.group(1).replace(",", ""));
        return v, (50.0 if v == 0 else 0.5)   # '$0' in a $k column means < $0.05k
    m = re.fullmatch(r"([+-]?[\d.]+)%", s)
    if m:
        dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        return float(m.group(1)) / 100, 0.5 * 10 ** (-dec - 2)
    m = re.fullmatch(r"([+-]?[\d.]+)", s)
    if m:
        dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        return float(m.group(1)), 0.5 * 10 ** (-dec)
    raise ValueError(s)

def cite(f, line, quote):
    txt = DOCS[f][line - 1]
    norm = lambda x: x.replace("\\", "")
    assert norm(quote) in norm(txt), f"quote not found {f}:{line}: {quote!r}\n  line: {txt[:200]}"
    return dict(file=f, line=line, quote=quote)

T = []
def add(id_, group, raw, f, line, quote=None, acceptance="secondary", unit=None, csv=None, note=None, value=None, tol=None):
    if value is None:
        value, tol = num(raw)
    t = dict(id=id_, group=group, value=value, tol=tol, acceptance=acceptance,
             source=cite(f, line, quote if quote is not None else raw))
    if unit: t["unit"] = unit
    if csv is not None: t["csv"] = csv
    if note: t["note"] = note
    T.append(t)

def table(f, header_start):
    L = DOCS[f]; i = next(k for k, l in enumerate(L) if l.startswith(header_start))
    hdr = [c.strip() for c in L[i].strip("|").split("|")]
    rows = []
    for k in range(i + 2, len(L)):
        if not L[k].startswith("|"): break
        rows.append((k + 1, [c.strip() for c in L[k].strip().strip("|").split("|")]))
    return hdr, rows

clean = lambda s: s.replace("**", "").strip()

# ---------------- 3a: FULL / IS / OOS, each trigger alone and combined
POL = [("Baseline", "baseline"), ("T1 original", "t1_original"), ("T1 optimized", "t1_optimized"),
       ("T2 original", "t2_original"), ("T2 optimized", "t2_optimized"), ("T4 original", "t4_original"),
       ("T4 optimized", "t4_optimized"), ("Combined original", "original"), ("Combined optimized", "optimized")]
main = pd.read_csv(f"{CSV}/results_main.csv"); main["pkey"] = main.period.str.split().str[0]
CSVCFG = {"baseline": "Baseline", "t1_original": "T1 original", "t1_optimized": "T1 optimized", "t2_original": "T2 original",
          "t2_optimized": "T2 optimized", "t4_original": "T4 original", "t4_optimized": "T4 optimized",
          "original": "Combined original", "optimized": "Combined optimized"}
COLMAP = {"CAGR": "CAGR", "Vol": "Vol", "Sharpe": "Sharpe", "Sortino": "Sortino", "Max DD": "MaxDD", "Calmar": "Calmar",
          "Turnover/yr": "turnover", "Events": "trig_events"}
hdr, rows = table(OT, "| Configuration | Period |")
for ln, r in rows:
    pol = next(p for pre, p in POL if clean(r[0]).startswith(pre)); per = clean(r[1])
    crow = main[(main.config.str.startswith(CSVCFG[pol] + " ") | (main.config == CSVCFG[pol])) & (main.pkey == per)]
    crow = crow[~crow.config.str.startswith("T1 optimized") | (pol == "t1_optimized")]
    assert len(crow) == 1, (pol, per, len(crow))
    for h, cell in zip(hdr[2:], r[2:]):
        m = COLMAP[h]
        primary = pol in ("baseline", "original", "optimized") and m in ("CAGR", "Sharpe", "MaxDD")
        group = "full_period" if per in ("FULL", "IS") else "oos_2000_2026"
        if per == "IS": group = "full_period_is"
        add(f"{group}.{pol}.{m}", group, clean(cell), OT, ln, quote=cell, acceptance="primary" if primary else "secondary",
            csv=dict(file="backtest/results_main.csv", value=float(crow.iloc[0][m])))

# PRD acceptance line (cross-check that PRD targets == doc table)
prd_ln = next(k + 1 for k, l in enumerate(DOCS[PRD]) if "optimized CAGR 12.5%" in l)
for id_, q in [("prd.optimized.CAGR", "optimized CAGR 12.5%"), ("prd.optimized.Sharpe", "Sharpe 0.62"),
               ("prd.optimized.MaxDD", "max drawdown −30.7%"), ("prd.baseline.CAGR", "baseline 12.4%"),
               ("prd.baseline.Sharpe", "0.55"), ("prd.baseline.MaxDD", "−46.7%")]:
    raw = q.split()[-1]
    add(id_, "prd_acceptance", raw, PRD, prd_ln, quote=q, acceptance="primary",
        note="PRD Section 11 Phase 5 acceptance numbers; must equal full_period FULL rows")

# ---------------- HEADLINE window Jan 1996 - Sep 2026 (PRD v3 Section 11 Phase 5; report lead). No research CSV exists for it.
hl_ln = next(k + 1 for k, l in enumerate(DOCS[PRD]) if "Headline run (January 1996" in l)
for pol, items in [("optimized", [("CAGR", "optimized CAGR 12.4%"), ("Sharpe", "Sharpe 0.78"), ("MaxDD", "max drawdown −30.7%")]),
                   ("baseline", [("CAGR", "baseline 12.4%"), ("Sharpe", "0.69"), ("MaxDD", "−46.7%")]),
                   ("original", [("CAGR", "original 12.0%"), ("Sharpe", "0.67"), ("MaxDD", "−46.4%")])]:
    for m, q in items:
        add(f"headline_1996.{pol}.{m}", "headline_1996", q.split()[-1], PRD, hl_ln, quote=q, acceptance="primary",
            note="PRD v3 (Nov 29, 2026) headline target; Claire's report lead window. Not in optimized-triggers.md or any research CSV.")

# ---------------- 3c: real-ETF window 2015-11..2026-09
etf = pd.read_csv(f"{CSV}/results_etf_era.csv")
hdr, rows = table(OT, "| Growth sleeve | Policy |")
ECOL = {"CAGR": "CAGR", "Vol": "Vol", "Sharpe": "Sharpe", "Sortino": "Sortino", "Max DD": "MaxDD", "Calmar": "Calmar", "Events": "events"}
for ln, r in rows:
    var = "etf_qqq" if r[0].startswith("QQQ") else "etf_basket"
    pol = {"Baseline": "baseline", "Combined original": "original", "Combined optimized": "optimized"}[clean(r[1])]
    crow = etf[(etf.sleeve.str.contains("QQQ") == (var == "etf_qqq")) & (etf.config == clean(r[1]))]
    assert len(crow) == 1
    for h, cell in zip(hdr[2:], r[2:]):
        m = ECOL[h]
        add(f"oos_etf_2015.{var}.{pol}.{m}", "oos_etf_2015", clean(cell), OT, ln, quote=cell,
            acceptance="primary" if (var == "etf_qqq" and m in ("CAGR", "Sharpe", "MaxDD")) else "secondary",
            csv=dict(file="backtest/results_etf_era.csv", value=float(crow.iloc[0][m])))

# ---------------- 3d: rolling 5-year windows (+ T6 glide)
gl = pd.read_csv(f"{CSV}/results_glide.csv")
hdr, rows = table(OT, "| Triggers | Glide end mix |")
GCOL = {"P5": "P5", "Median": "Median", "Mean": "Mean", "P95": "P95", "P(loss)": "P_loss",
        "2031→33 return, P5": "seg31_33_P5", "2031→33 IQR": "seg31_33_IQR"}
ENDS = {"none": None, "15/55/10/20": [0.15, 0.55, 0.10, 0.20], "10/50/5/35": [0.10, 0.50, 0.05, 0.35], "20/60/10/10": [0.20, 0.60, 0.10, 0.10]}
STARTS = {"—": None, "2031.0": 36, "2030.75": 33, "2030.0": 24}
CSVEND = {"none": "none", "15/55/10/20": "E1", "10/50/5/35": "E2", "20/60/10/10": "E3"}
for ln, r in rows:
    pol = "baseline" if clean(r[0]) == "none" else "optimized"
    endk = clean(r[1]).split()[0]; st = STARTS[clean(r[2])]
    key = f"{pol}.end_{endk.replace('/', '-')}.start_{st if st is not None else 'none'}"
    crow = gl[(gl.triggers == ("no triggers" if pol == "baseline" else "optimized T1+T2+T4")) & (gl.glide_end.str.startswith(CSVEND[endk]))
              & (gl.glide_start.str.contains(f"month {st})", regex=False) if st is not None else gl.glide_start == "-")]
    assert len(crow) == 1, (key, len(crow))
    for h, cell in zip(hdr[3:], r[3:]):
        m = GCOL[h]
        primary = key == "optimized.end_10-50-5-35.start_33"
        t = dict(policy=pol, glide_end=ENDS[endk], glide_start_month=st)
        add(f"rolling_5y.{key}.{m}", "rolling_5y", clean(cell), OT, ln, quote=cell, acceptance="primary" if primary else "secondary",
            csv=dict(file="backtest/results_glide.csv", value=float(crow.iloc[0][m])))
        T[-1]["window_cfg"] = t
add("rolling_5y.n_windows", "rolling_5y", None, OT, 118, quote="675 rolling 5-year windows", value=675, tol=0, acceptance="primary")

# ---------------- 3e: T5 Monte Carlo coverage (incl. cautious -3%/yr case)
mc = pd.read_csv(f"{CSV}/results_t5_mc.csv")
hdr, rows = table(OT, "| Scenario | Reserve R")
MCOL = {"P(A alone ≥ R)": "P_A_alone", "P(funded with B)": "P_funded_with_B", "C P10": "C_P10", "C median": "C_median"}
for ln, r in rows:
    hc = "haircut" if "−3%" in r[0] else "historical"
    y = float(re.search(r"\(([\d.]+)%\)", r[1]).group(1)) / 100
    pol = "earmark" if "earmark" in r[2] else "transfer_2033"
    crow = mc[(mc.scenario.str.startswith(hc)) & (abs(mc.reserve_yield - y) < 1e-9) & (mc.policy.str.contains("earmark (FR", regex=False) == (pol == "earmark"))]
    assert len(crow) == 1
    add(f"t5_mc.{hc}.y{y}.{pol}.reserve", "t5_mc", None, OT, ln, quote=r[1].split(" (")[0], value=num(r[1].split(" (")[0])[0], tol=0.5,
        csv=dict(file="backtest/results_t5_mc.csv", value=float(crow.iloc[0]["reserve"])))
    for h, cell in zip(hdr[3:], r[3:]):
        m = MCOL[h]
        add(f"t5_mc.{hc}.y{y}.{pol}.{m}", "t5_mc", clean(cell), OT, ln, quote=cell,
            acceptance="primary" if (pol == "transfer_2033" and abs(y - 0.02) < 1e-9 and m == "P_funded_with_B") else "secondary",
            csv=dict(file="backtest/results_t5_mc.csv", value=float(crow.iloc[0][m])))
add("t5_mc.stress.A_2013", "t5_mc", "\\$392,120", OT, 150, acceptance="secondary")
add("t5_mc.stress.B_2013", "t5_mc", "\\$200,460", OT, 150, acceptance="secondary")

# ---------------- Episodes (prose, research doc). Section B returns over the doc's window.
ep = pd.read_csv(f"{CSV}/results_episodes.csv").set_index("episode")
CE = {"baseline": "Baseline (quarterly rebalance only)", "original": "Combined original (T1+T2+T4)",
      "optimized": "Combined optimized (T1+T2+T4)", "t1_optimized": "T1 optimized (defensive tiers + SMA re-entry)"}
def epcsv(key, pol, worst=False):
    row = ep.loc[[i for i in ep.index if i.startswith(key)][0]]
    return dict(file="backtest/results_episodes.csv", value=float(row["S&P500 TR" if pol == "sp500_tr" else CE[pol] + (" | worst DD" if worst else "")]))
EPIS = {  # id: (window start, end, research-CSV episode prefix)
    "e1973": ("1973-01", "1974-09", "1973-74"), "e1987": ("1987-09", "1987-12", "1987"), "edotcom": ("2000-04", "2002-09", "Dot-com"),
    "egfc": ("2007-11", "2009-02", "GFC"), "e2009mom": ("2009-03", "2009-12", "2009 momentum"), "ecovid": ("2020-02", "2020-12", "COVID"),
    "e2022": ("2022-01", "2022-12", "2022"), "e2018": ("2018-10", "2019-06", "2018"), "e2025": ("2025-02", "2025-09", "2025")}
E = []
def ep_add(e, pol, raw, line, quote=None, worst=False, primary=False):
    a, b, key = EPIS[e]; m = "worst_dd" if worst else "total_return"
    add(f"episodes.{e}.{pol}.{m}", "episodes", raw, MR, line, quote=quote or raw, acceptance="primary" if primary else "secondary",
        csv=epcsv(key, pol, worst))
    T[-1]["window"] = [a, b]
req = {"egfc", "e2009mom", "ecovid", "e2022"}  # PRD-named episodes are primary
for e, line, items in [
    ("e1973", 30, [("baseline", "−43.3%"), ("original", "−45.1%"), ("optimized", "−25.6%")]),
    ("e1987", 38, [("baseline", "−24.1%"), ("optimized", "−23.6%")]),
    ("edotcom", 48, [("baseline", "−46.7%"), ("original", "−46.4%"), ("optimized", "−30.7%"), ("t1_optimized", "−36.0%")]),
    ("egfc", 57, [("baseline", "−43.3%"), ("original", "−44.1%"), ("optimized", "−28.4%")]),
    ("e2009mom", 64, [("sp500_tr", "+54.2%"), ("baseline", "+46.1%"), ("original", "+50.9%"), ("optimized", "+33.8%")]),
    ("ecovid", 77, [("baseline", "+24.4%"), ("original", "+21.0%"), ("optimized", "+18.4%")]),
    ("e2022", 88, [("baseline", "−18.6%"), ("optimized", "−19.3%")]),
    ("e2018", 95, [("baseline", "+1.8%"), ("optimized", "−1.7%")]),
    ("e2025", 96, [("baseline", "+13.6%"), ("original", "+13.6%"), ("optimized", "+13.6%")]),
]:
    for pol, raw in items:
        ep_add(e, pol, raw, line, primary=(e in req and pol in ("baseline", "optimized", "original")))
for pol, raw in [("baseline", "−15.7%"), ("original", "−17.1%"), ("optimized", "−13.3%")]:
    ep_add("ecovid", pol, raw, 77, worst=True, primary=True)
ep_add("e2022", "baseline", "−25.1%", 88, worst=True, primary=True)
ep_add("e2022", "optimized", "−21.2%", 88, worst=True, primary=True)

# Trades: optimized T1 defensive on / re-entry months, T4 trim window (doc prose)
def trade(id_, val, line, quote, primary=False, note=None):
    T.append(dict(id=id_, group="episode_trades", value=val, tol=0, acceptance="primary" if primary else "secondary",
                  source=cite(MR, line, quote), **({"note": note} if note else {})))
trade("episode_trades.e1973.t1_on", "1973-04", 29, "Optimized T1 went defensive in Apr 1973")
trade("episode_trades.e1973.t1_off", "1975-01", 29, "re-entered in Jan 1975")
trade("episode_trades.e1987.t1_on", "1987-10", 37, "T1 fired at the end of October")
trade("episode_trades.e1987.t1_off", "1988-06", 37, "re-entered in Jun 1988")
trade("episode_trades.edotcom.t1_on", "2000-11", 47, "T1 went defensive in Nov 2000")
trade("episode_trades.edotcom.t4_on", "1999-01", 47, "from Jan 1999 to Mar 2001")
trade("episode_trades.edotcom.t4_off", "2001-03", 47, "from Jan 1999 to Mar 2001",
      note="Read with the same convention the doc uses for T1 ('re-entered in Jun 2009' = first month-end whose targets are restored): Mar 2001 = restore month. Last month with the trim in force is Feb 2001.")
trade("episode_trades.egfc.t1_on", "2008-01", 56, "first month-end DD ≥ 10% was Jan 2008, and T1 went defensive then", primary=True)
trade("episode_trades.egfc.t1_off", "2009-06", 56, "It re-entered in Jun 2009", primary=True)
trade("episode_trades.ecovid.t1_on", "2020-02", 76, "T1 went defensive then", primary=True)
trade("episode_trades.ecovid.t1_off", "2020-05", 76, "re-entered at the end of May", primary=True)
trade("episode_trades.e2022.t1_on", "2022-04", 87, "T1 was defensive from Apr to Nov 2022", primary=True)
trade("episode_trades.e2022.t1_off", "2022-11", 87, "T1 was defensive from Apr to Nov 2022", primary=True,
      note="Doc wording 'Apr to Nov' read as re-entry at the Nov 2022 month-end (matches research_episodes.csv T1_def_off=2022-11).")
trade("episode_trades.e2018.t1_on", "2018-12", 95, "T1 went defensive in Dec 2018")
trade("episode_trades.e2018.t1_off", "2019-02", 95, "re-entered in Feb 2019")
trade("episode_trades.e2025.t1_on", "never", 96, "no trigger fired")

# Data-layer facts for the episodes (Phase 1 proxy series; monthly compounding, research conventions)
def data(id_, raw, line, quote, window, series, primary=False):
    add(id_, "episode_data", raw, MR, line, quote=quote, acceptance="primary" if primary else "secondary")
    T[-1]["window"] = window; T[-1]["series"] = series
data("episode_data.egfc.MKT", "−46.7%", 54, "market −46.7%", ["2007-11", "2009-03"], "MKT")
data("episode_data.egfc.MOM", "−44.9%", 54, "momentum proxy −44.9%", ["2007-11", "2009-03"], "MOM")
data("episode_data.egfc.QUAL", "−35.4%", 54, "quality proxy −35.4%", ["2007-11", "2009-03"], "QUAL")
data("episode_data.egfc.GRO", "−44.6%", 54, "tech −44.6%", ["2007-11", "2009-03"], "GRO")
data("episode_data.egfc.UMD", "+15.4%", 54, "UMD +15.4%", ["2007-11", "2009-03"], "UMD")
data("episode_data.e2009mom.UMD", "−49.4%", 61, "UMD **−49.4%**", ["2009-03", "2009-05"], "UMD")
data("episode_data.e2009mom.MOM", "+11.8%", 61, "momentum proxy rose +11.8%", ["2009-03", "2009-05"], "MOM")
data("episode_data.e2009mom.MKT", "+26.1%", 61, "market rose +26.1%", ["2009-03", "2009-05"], "MKT")
data("episode_data.e2009mom.QUAL", "+23.1%", 61, "quality proxy +23.1%", ["2009-03", "2009-05"], "QUAL")
data("episode_data.e2009mom.UMD_Apr2009", "−34.4%", 61, "Apr 2009 alone was −34.4%", ["2009-04", "2009-04"], "UMD")
data("episode_data.e2022.MOM", "−10.5%", 85, "momentum proxy (SPMO) −10.5%", ["2022-01", "2022-12"], "MOM")
data("episode_data.e2022.MKT", "−18.2%", 85, "S&P TR −18.2%", ["2022-01", "2022-12"], "MKT")
data("episode_data.e2022.QUAL", "−20.5%", 85, "quality −20.5%", ["2022-01", "2022-12"], "QUAL")
data("episode_data.e2022.UMD", "+20.2%", 85, "UMD +20.2%", ["2022-01", "2022-12"], "UMD")
data("episode_data.e2016.MOM", "+7.2%", 97, "SPMO +7.2%", ["2016-01", "2016-12"], "MOM")
data("episode_data.e2016.MKT", "+12.0%", 97, "S&P +12.0%", ["2016-01", "2016-12"], "MKT")
data("episode_data.e2016.QUAL", "+8.7%", 97, "QUAL +8.7%", ["2016-01", "2016-12"], "QUAL")
data("episode_data.e2016.UMD", "−18.2%", 97, "UMD −18.2%", ["2016-01", "2016-12"], "UMD")
data("episode_data.e2020rot.MOM", "+11.4%", 78, "SPMO +11.4%", ["2020-11", "2021-03"], "MOM")
data("episode_data.e2020rot.MKT", "+22.3%", 78, "SPY +22.3%", ["2020-11", "2021-03"], "MKT")
data("episode_data.e2020rot.QUAL", "+21.5%", 78, "QUAL +21.5%", ["2020-11", "2021-03"], "QUAL")
data("episode_data.e2020rot.UMD", "−23.0%", 78, "UMD −23.0%", ["2020-11", "2021-03"], "UMD")
for mon, raw, q in [("1932-08", "−52.6%", "Aug 1932 −52.6%"), ("1932-07", "−45.6%", "Jul 1932 −45.6%"), ("1939-09", "−31.4%", "Sep 1939 −31.4%"),
                    ("2001-01", "−25.4%", "Jan 2001 −25.4%"), ("1938-06", "−24.9%", "Jun 1938 −24.9%")]:
    data(f"episode_data.umd_crash.{mon}", raw, 62, q, [mon, mon], "UMD")

out = dict(
    generated_by="validation/build_targets.py", documents={f: os.path.join(W, f) for f in (OT, MR, PRD)},
    tolerance_rule="'Within rounding': |reproduced - value| <= tol, where tol = half a unit in the last digit the document prints "
                   "(e.g. 12.5% -> 0.0005, 0.62 -> 0.005, $176.3k -> $50). Dates/counts are exact.",
    acceptance_rule="Phase 5 passes when every 'primary' target passes; 'secondary' failures need a variance note.",
    not_in_docs=[
        "No research figure for dot-com T1 re-entry month (research_episodes.csv says 2002-03, doc is silent) -> no target.",
        "Original-set Section B returns for 1987 and 2022, and worst-DD for GFC/1973/dot-com, are not stated in the docs -> CSV-only (no doc target).",
        "Real-ETF window has no per-episode or turnover figures in the docs -> only table 3c metrics.",
        "No per-trade dollar/share amounts exist in the research (engine works in weights), so 'trades' are validated as trigger state dates.",
        "T5 MC row for -3%/yr at 2.5% yield is in results_t5_mc.csv but not in the doc table -> CSV-only.",
        "Trigger 3 and stock-level Trigger 4 have no backtest figures (not backtestable from free data).",
    ],
    targets=T)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reference_targets.json"), "w"), indent=1, ensure_ascii=False)
from collections import Counter
print(len(T), "targets;", dict(Counter(t["group"] for t in T)), "primary:", sum(t["acceptance"] == "primary" for t in T))
