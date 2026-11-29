"""SEC EDGAR filing dates for the fiscal periods in t3_inputs.csv.

Source: https://data.sec.gov/submissions/CIK##########.json (ticker->CIK via
https://www.sec.gov/files/company_tickers.json). Descriptive User-Agent with a contact, <10 requests/second,
raw responses cached in store/raw/sec/. Never invents a date: unmatched periods stay blank with a warning.

Matching order for one (ticker, period_end, freq):
  1. sec_edgar                    a filing of the right form whose reportDate is within ±TOL_DAYS of period_end
                                  (annual: 10-K/20-F/40-F; quarterly: 10-Q, else an annual form for a Q4 period,
                                  else the LARGEST matching 6-K filed within 120 days = the interim financial statements
                                  — foreign filers; 6-K matching is fuzzy -> info warning)
  1b. sec_edgar_ipo_prospectus   annual rows only, when no 10-K/20-F/40-F was filed within a year of period_end:
                                  the earliest original S-1/F-1 filed after period_end (within 456 days) -> info warning
  2. sec_edgar_first_after_period the first right-form filing filed after period_end (within 200 days) -> warn
  3. yfinance_earnings_date       first Yahoo earnings date after period_end (within 120 days) — NOT a filing -> warn
  4. blank                        -> warn
"""
from __future__ import annotations
import datetime as dt
import json
import time
from pathlib import Path
import pandas as pd
import requests

from . import config
from .warnings_ import Warning_

USER_AGENT = "Wharton rebalancing checker research (contact: 28clairehuang@gmail.com)"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/{name}"
MIN_INTERVAL_S = 0.15          # <= ~7 requests/second
TOL_DAYS = 5
ANNUAL_FORMS = ("10-K", "20-F", "40-F")
QUARTERLY_FORMS = ("10-Q",)
FOREIGN_INTERIM_FORMS = ("6-K",)
IPO_FORMS = ("S-1", "F-1")            # first public registration statement (amendments / 424B4 come later)
IPO_WINDOW_DAYS = 456                 # audited annual statements may sit in a prospectus for up to ~15 months
_last_call = [0.0]
COLS = ["form", "filingDate", "reportDate", "accessionNumber", "primaryDocument", "size"]


def _dir() -> Path:
    d = config.STORE / "sec"; d.mkdir(parents=True, exist_ok=True)
    return d


def _get(url: str) -> bytes:
    wait = MIN_INTERVAL_S - (time.monotonic() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate"}, timeout=30)
    _last_call[0] = time.monotonic()
    r.raise_for_status()
    return r.content


def _cached_json(name: str, url: str, live: bool) -> tuple[dict | None, str]:
    """Live fetch (cached as <name>), else the cached copy. Returns (json, 'live'|'cache'|'')."""
    p = _dir() / name
    if live:
        try:
            b = _get(url); p.write_bytes(b)
            return json.loads(b), "live"
        except Exception:
            pass
    if p.exists():
        return json.loads(p.read_text()), "cache"
    return None, ""


def ticker_ciks(live: bool = True) -> tuple[dict, str]:
    d, how = _cached_json("company_tickers.json", TICKERS_URL, live)
    if not d:
        return {}, how
    return {v["ticker"].upper(): int(v["cik_str"]) for v in d.values()}, how


def submissions(cik: int, live: bool = True, need_before: dt.date | None = None) -> tuple[pd.DataFrame, str]:
    """All filings (recent + older pages if `need_before` is older than the recent block)."""
    name = f"CIK{cik:010d}.json"
    d, how = _cached_json(name, SUBMISSIONS_URL.format(name=name), live)
    if not d:
        return pd.DataFrame(columns=COLS), how
    frames = [pd.DataFrame(d["filings"]["recent"])]
    if need_before is not None and len(frames[0]):
        oldest = pd.to_datetime(frames[0].filingDate).min().date()
        if need_before < oldest:
            for f in d["filings"].get("files", []):
                od, _ = _cached_json(f["name"], SUBMISSIONS_URL.format(name=f["name"]), live)
                if od:
                    frames.append(pd.DataFrame(od))
    df = pd.concat(frames, ignore_index=True).reindex(columns=COLS)
    df["size"] = pd.to_numeric(df["size"], errors="coerce")
    df["filingDate"] = pd.to_datetime(df.filingDate, errors="coerce")
    df["reportDate"] = pd.to_datetime(df.reportDate.replace("", None), errors="coerce")
    return df, how


def match_filing(subs: pd.DataFrame, period_end, freq: str) -> dict:
    """Pure function: find the filing that reported `period_end`. Returns dict(date, form, source, note)."""
    pe = pd.Timestamp(period_end)
    if subs is None or subs.empty:
        return dict(date=None, form=None, source=None, note="no EDGAR filings")
    s = subs[subs.filingDate >= pe]                                # a report is filed after its period ends
    near = s[(s.reportDate - pe).abs() <= pd.Timedelta(days=TOL_DAYS)]

    def first(df, forms):
        x = df[df.form.isin(forms)]
        if forms == FOREIGN_INTERIM_FORMS:
            # several 6-Ks share a reportDate (monthly revenue, earnings release, financial statements);
            # take the largest one filed within 120 days = the interim financial-statements report
            x = x[x.filingDate <= pe + pd.Timedelta(days=120)].sort_values(["size", "filingDate"],
                                                                         ascending=[False, True])
        else:
            x = x.sort_values("filingDate")
        return None if x.empty else x.iloc[0]

    order = [(ANNUAL_FORMS, "")] if freq == "A" else \
            [(QUARTERLY_FORMS, ""), (ANNUAL_FORMS, "Q4 period reported in the annual form"),
             (FOREIGN_INTERIM_FORMS, "largest 6-K with this reportDate filed within 120 days (foreign filer's "
                                     "interim financial statements; 6-K matching is fuzzy)")]
    for forms, note in order:
        r = first(near, forms)
        if r is not None:
            if forms == FOREIGN_INTERIM_FORMS and isinstance(r.primaryDocument, str):
                note += f"; document {r.primaryDocument}"
            return dict(date=r.filingDate.date().isoformat(), form=r.form, source="sec_edgar", note=note)
    if freq == "A" and s[s.form.isin(ANNUAL_FORMS) & (s.filingDate <= pe + pd.Timedelta(days=365))].empty:
        # IPO case: the fiscal year was never reported in a 10-K/20-F/40-F; it first appeared in the IPO
        # registration statement. Use the earliest original S-1/F-1 filed after the period end (within ~15 months).
        x = s[s.form.isin(IPO_FORMS) & (s.filingDate <= pe + pd.Timedelta(days=IPO_WINDOW_DAYS))]
        x = x.sort_values("filingDate")
        if not x.empty:
            r = x.iloc[0]
            p424 = s[(s.form == "424B4") & (s.filingDate >= r.filingDate)].sort_values("filingDate")
            note = ("fiscal year not covered by any 10-K/20-F/40-F; earliest IPO registration statement filed after "
                    "the period end" + (f" (final 424B4 prospectus filed {p424.iloc[0].filingDate.date()})"
                                        if len(p424) else ""))
            return dict(date=r.filingDate.date().isoformat(), form=r.form, source="sec_edgar_ipo_prospectus",
                        note=note)
    forms = ANNUAL_FORMS if freq == "A" else QUARTERLY_FORMS + ANNUAL_FORMS
    r = first(s[s.filingDate <= pe + pd.Timedelta(days=200)], forms)
    if r is not None:
        return dict(date=r.filingDate.date().isoformat(), form=r.form, source="sec_edgar_first_after_period",
                    note="no reportDate match; first filing of that form type after the period end")
    return dict(date=None, form=None, source=None, note="no EDGAR filing matched")


def yf_earnings_date(ticker: str, period_end) -> str | None:
    """Fallback only: first Yahoo earnings date after the period end (within 120 days). Not a filing date."""
    try:
        import yfinance as yf
        ed = yf.Ticker(ticker).get_earnings_dates(limit=24)
        if ed is None or ed.empty:
            return None
        pe = pd.Timestamp(period_end)
        ds = sorted(pd.Timestamp(x).tz_localize(None).normalize() for x in ed.index)
        ds = [x for x in ds if pe < x <= pe + pd.Timedelta(days=120)]
        return ds[0].date().isoformat() if ds else None
    except Exception:
        return None


def attach_filing_dates(t3: pd.DataFrame, live: bool = True, earnings_fallback=yf_earnings_date):
    """Add filing_date/form/source for period_end and prior_period_end. Returns (t3, warnings, meta)."""
    warns, meta = [], {"ticker_map": "", "submissions": {}}
    t3 = t3.copy()
    for c in ("filing_date", "filing_form", "filing_date_source",
              "prior_filing_date", "prior_filing_form", "prior_filing_date_source"):
        t3[c] = None
    ciks, how = ticker_ciks(live)
    meta["ticker_map"] = how
    if not ciks:
        warns.append(Warning_("FETCH_FAILED", "warn", "fundamentals", "SEC company_tickers.json unavailable "
                              "(live and cache); filing dates fall back to yfinance earnings dates", triggers=["T3"]))
    elif how == "cache":
        warns.append(Warning_("FALLBACK_SOURCE", "warn", "fundamentals", "SEC ticker map from cache", triggers=["T3"]))
    subs_by = {}
    for t in sorted(t3.ticker.unique()):
        cik = ciks.get(t)
        if cik is None:
            subs_by[t] = None
            continue
        rows = t3[t3.ticker == t]
        dates = pd.to_datetime(pd.concat([rows.period_end, rows.prior_period_end]).dropna())
        subs, how = submissions(cik, live, need_before=dates.min().date() if len(dates) else None)
        meta["submissions"][t] = {"cik": cik, "how": how, "filings": len(subs)}
        if how == "cache":
            warns.append(Warning_("FALLBACK_SOURCE", "warn", "fundamentals", f"{t}: SEC submissions from cache",
                                  ticker=t, triggers=["T3"]))
        if subs.empty:
            warns.append(Warning_("FETCH_FAILED", "warn", "fundamentals", f"{t}: no SEC submissions (live or cache)",
                                  ticker=t, triggers=["T3"]))
        subs_by[t] = subs
    for i, r in t3.iterrows():
        freq = "A" if r.basis == "annual" else "Q"
        for pre, pe in (("", r.period_end), ("prior_", r.prior_period_end)):
            if pe is None or pd.isna(pe) or pe == "":
                continue
            m = match_filing(subs_by.get(r.ticker), pe, freq)
            if m["date"] is None and earnings_fallback is not None:
                ed = earnings_fallback(r.ticker, pe)
                if ed:
                    m = dict(date=ed, form="earnings_release", source="yfinance_earnings_date",
                             note="no EDGAR match; Yahoo earnings date used (not a filing date)")
            t3.at[i, f"{pre}filing_date"] = m["date"]
            t3.at[i, f"{pre}filing_form"] = m["form"]
            t3.at[i, f"{pre}filing_date_source"] = m["source"]
            label = f"{r.ticker} {r.basis} {'prior ' if pre else ''}period {pe}"
            if m["date"] is None:
                warns.append(Warning_("FILING_DATE_MISSING", "warn", "fundamentals",
                                      f"{label}: no filing date found ({m['note']}); left blank", ticker=r.ticker,
                                      triggers=["T3"], last_date=str(pe), detail={"basis": r.basis}))
            elif m["source"] != "sec_edgar" or m["note"]:
                warns.append(Warning_("FILING_DATE_FALLBACK",
                                      "info" if m["source"] in ("sec_edgar", "sec_edgar_ipo_prospectus") else "warn",
                                      "fundamentals", f"{label}: {m['form']} filed {m['date']} via {m['source']}"
                                      + (f" — {m['note']}" if m["note"] else ""), ticker=r.ticker, triggers=["T3"],
                                      last_date=m["date"], detail={"basis": r.basis, "source": m["source"],
                                                                   "form": m["form"]}))
    return t3, warns, meta
