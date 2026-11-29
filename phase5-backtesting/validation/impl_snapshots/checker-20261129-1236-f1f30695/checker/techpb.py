"""Trigger 4 input: tech (French BusEq) vs market relative price-to-book, with a 10-year z-score.

PROXY. True monthly sector P/B history is not freely available. This follows the research backtest
(backtest/data.py::signals) exactly: annual French book equity, price-updated monthly. See DATA_FORMATS.md.
"""
from __future__ import annotations
import datetime as dt
import io
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import requests

from . import config
from .schema import TECH_PB
from .warnings_ import Warning_


def fetch_french(name: str, live: bool = True) -> tuple[str, str, list[Warning_]]:
    """Return (csv_text, source_label, warnings). Caches the zip under store/raw/french/."""
    warns = []
    d = config.STORE / "french"; d.mkdir(parents=True, exist_ok=True)
    fn = config.FRENCH_FILES[name]
    if live:
        try:
            r = requests.get(config.FRENCH_BASE + fn, timeout=60,
                             headers={"User-Agent": "Mozilla/5.0 (rebalancing-checker research)"})
            r.raise_for_status()
            ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            (d / f"{ts}_{fn}").write_bytes(r.content)
            return _unzip(r.content), "french-live", warns
        except Exception as e:
            warns.append(Warning_("FETCH_FAILED", "warn", "tech_pb",
                                  f"Ken French download {fn} failed: {type(e).__name__}: {str(e)[:150]}",
                                  triggers=["T4"]))
    cached = sorted(d.glob(f"*_{fn}"), reverse=True)
    if cached:
        warns.append(Warning_("FALLBACK_SOURCE", "warn", "tech_pb", f"using cached {cached[0].name}",
                              triggers=["T4"]))
        return _unzip(cached[0].read_bytes()), f"french-cache:{cached[0].name}", warns
    lp: Path = config.FRENCH_LOCAL_FALLBACK[name]
    if lp.exists():
        warns.append(Warning_("FALLBACK_SOURCE", "warn", "tech_pb", f"using research copy {lp}",
                              triggers=["T4"]))
        return _unzip(lp.read_bytes()), f"research-file:{lp.name}", warns
    raise FileNotFoundError(f"no French data available for {name}")


def _unzip(b: bytes) -> str:
    z = zipfile.ZipFile(io.BytesIO(b))
    return z.read(z.namelist()[0]).decode("latin1")


def ff_section(text: str, title: str, annual: bool = False) -> pd.DataFrame:
    """Parse one table from a French CSV (same logic as backtest/load.py::ff_section)."""
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if title in l)
    if lines[i].lstrip().startswith(","):   # the title line *is* the header (factors file)
        hdr, start = lines[i], i + 1
    else:
        hdr, start = lines[i + 1], i + 2
    rows = []
    for l in lines[start:]:
        if not l.strip() or not l.strip()[0].isdigit():
            break
        rows.append(l)
    df = pd.read_csv(io.StringIO(hdr + "\n" + "\n".join(rows)), index_col=0)
    df.columns = [c.strip() for c in df.columns]
    idx = df.index.astype(str).str.strip()
    if annual:
        df.index = idx.astype(int)
    else:
        df.index = pd.PeriodIndex([f"{s[:4]}-{s[4:]}" for s in idx], freq="M")
    return df.replace([-99.99, -999], np.nan).astype(float)


def french_rel_pb(ind_text: str, fac_text: str) -> pd.Series:
    ind = ff_section(ind_text, "Average Value Weighted Returns -- Monthly") / 100
    nfirm = ff_section(ind_text, "Number of Firms in Portfolios")
    fsize = ff_section(ind_text, "Average Firm Size")
    beme = ff_section(ind_text, "Sum of BE / Sum of ME", annual=True)
    fac = ff_section(fac_text, ",Mkt-RF") / 100
    me_ind = nfirm * fsize
    rel_ret = (1 + ind["BusEq"]) / (1 + (fac["Mkt-RF"] + fac["RF"]))
    rel = {}
    for y in beme.index:
        if y < 1930:
            continue
        dec = pd.Period(f"{y-1}-12", "M")
        if dec not in me_ind.index:
            continue
        ME = me_ind.loc[dec]; BE = beme.loc[y] * ME
        rel[y] = np.log((1 / beme.loc[y, "BusEq"]) / (ME.sum() / BE.sum()))
    rel = pd.Series(rel)
    out = pd.Series(index=ind.index, dtype=float)
    for p in ind.index:
        y = p.year if p.month >= 7 else p.year - 1   # anchor for year y is known from July of y
        if y not in rel.index or pd.isna(rel[y]):
            continue
        cum = np.log(rel_ret.loc[pd.Period(f"{y}-01", "M"):p])
        if cum.isna().any():
            continue
        out[p] = rel[y] + cum.sum()
    return out.dropna()


def build_tech_pb(french: pd.Series, monthly: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add the labelled XLK/SPY nowcast after the last French month (complete months only)."""
    s = french.copy()
    src = pd.Series("french", index=s.index)
    if monthly is not None and not monthly.empty and len(s):
        m = monthly[monthly.month_complete.astype(bool)]
        x = m[m.ticker == "XLK"].set_index("month")["ret_m"]
        b = m[m.ticker == "SPY"].set_index("month")["ret_m"]
        last = s.index[-1]; val = s.iloc[-1]; p = last + 1
        while str(p) in x.index and str(p) in b.index and pd.notna(x[str(p)]) and pd.notna(b[str(p)]):
            val = val + np.log((1 + x[str(p)]) / (1 + b[str(p)]))
            s[p] = val; src[p] = "nowcast_xlk_spy"; p += 1
    s = s.sort_index()
    mu = s.rolling(config.Z_WINDOW_MONTHS, min_periods=config.Z_MIN_MONTHS).mean()
    sd = s.rolling(config.Z_WINDOW_MONTHS, min_periods=config.Z_MIN_MONTHS).std()
    d12 = s - s.shift(12)
    # shift(12) is positional; the series is contiguous monthly (checked below), so 12 rows = 12 months
    contiguous = (pd.Series(s.index, index=s.index).diff().apply(lambda v: getattr(v, "n", 1)) == 1)
    if not contiguous.iloc[1:].all():
        d12 = pd.Series({p: s[p] - s[p - 12] if (p - 12) in s.index else np.nan for p in s.index})
    df = pd.DataFrame({"month": s.index.astype(str), "rel_pb_log": s.values, "rel_pb": np.exp(s.values),
                       "z_10y": ((s - mu) / sd).values, "chg_12m_log": d12.values,
                       "chg_12m": np.exp(d12.values) - 1, "source": src.reindex(s.index).values,
                       "is_proxy": True})
    return df[TECH_PB].reset_index(drop=True)


def load_tech_pb(monthly: pd.DataFrame | None, live: bool = True):
    warns, meta = [], {}
    try:
        ind_text, s1, w1 = fetch_french("industry12", live)
        fac_text, s2, w2 = fetch_french("factors", live)
        warns += w1 + w2
        meta["sources"] = {"industry12": s1, "factors": s2}
        meta["crsp_build"] = ind_text.splitlines()[0].strip()
    except Exception as e:
        warns.append(Warning_("FETCH_FAILED", "error", "tech_pb", f"no French data: {e}", triggers=["T4"]))
        return pd.DataFrame(columns=TECH_PB), warns, meta
    fr = french_rel_pb(ind_text, fac_text)
    df = build_tech_pb(fr, monthly)
    warns.append(Warning_("PROXY", "info", "tech_pb",
                          "tech_pb is a proxy: French BusEq vs market P/B from annual book equity, "
                          "price-updated monthly (BE/ME published to 2 decimals). Not a true monthly P/B.",
                          triggers=["T4"], last_date=str(fr.index[-1]) if len(fr) else None))
    now = df[df.source == "nowcast_xlk_spy"]
    if len(now):
        warns.append(Warning_("PROXY", "warn", "tech_pb",
                              f"{len(now)} month(s) after the last French month ({fr.index[-1]}) are an "
                              "XLK-vs-SPY nowcast, not French data", triggers=["T4"],
                              last_date=now.month.iloc[-1],
                              detail={"nowcast_months": now.month.tolist()}))
    meta["last_french_month"] = str(fr.index[-1]) if len(fr) else None
    return df, warns, meta
