import pandas as pd, numpy as np, io, os
D = "/workspace/wharton/data"

def ff_section(fname, header_line_contains, start_after=0, annual=False):
    lines = open(os.path.join(D, fname), encoding="latin1").read().splitlines()
    # find section title
    i = next(k for k, l in enumerate(lines) if k >= start_after and header_line_contains in l)
    hdr = lines[i + 1]
    rows = []
    for l in lines[i + 2:]:
        if not l.strip() or not l.strip()[0].isdigit():
            break
        rows.append(l)
    df = pd.read_csv(io.StringIO(hdr + "\n" + "\n".join(rows)), index_col=0)
    df.columns = [c.strip() for c in df.columns]
    df.index = df.index.astype(str).str.strip()
    if not annual:
        df.index = pd.PeriodIndex([f"{s[:4]}-{s[4:]}" for s in df.index], freq="M")
    else:
        df.index = df.index.astype(int)
    df = df.replace([-99.99, -999], np.nan)
    return df

def french():
    fac = ff_section("F-F_Research_Data_Factors.csv", ",Mkt-RF", 0)  # header line itself
    return fac

def load_all():
    # factors: header is first ',Mkt-RF' line; our parser expects title line; handle manually
    lines = open(f"{D}/F-F_Research_Data_Factors.csv").read().splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith(",Mkt-RF"))
    rows = []
    for l in lines[i+1:]:
        if not l.strip() or not l.strip()[0].isdigit(): break
        rows.append(l)
    fac = pd.read_csv(io.StringIO(lines[i] + "\n" + "\n".join(rows)), index_col=0)
    fac.index = pd.PeriodIndex([f"{str(s)[:4]}-{str(s)[4:]}" for s in fac.index], freq="M")
    fac = fac / 100
    mom6 = ff_section("6_Portfolios_ME_Prior_12_2.csv", "Average Value Weighted Returns -- Monthly") / 100
    op6 = ff_section("6_Portfolios_ME_OP_2x3.csv", "Average Value Weighted Returns -- Monthly") / 100
    ind = ff_section("12_Industry_Portfolios.csv", "Average Value Weighted Returns -- Monthly") / 100
    nfirm = ff_section("12_Industry_Portfolios.csv", "Number of Firms in Portfolios")
    fsize = ff_section("12_Industry_Portfolios.csv", "Average Firm Size")
    beme = ff_section("12_Industry_Portfolios.csv", "Sum of BE / Sum of ME", annual=True)
    yf = pd.read_csv(f"{D}/yf_close.csv", index_col=0, parse_dates=True)
    return fac, mom6, op6, ind, nfirm, fsize, beme, yf

def monthly_ret(px):
    m = px.resample("ME").last()
    r = m.pct_change()
    r.index = r.index.to_period("M")
    # first month is partial -> drop first valid return per column
    for c in r.columns:
        fv = px[c].first_valid_index()
        if fv is not None:
            r.loc[pd.Period(fv, "M"), c] = np.nan
    return r
