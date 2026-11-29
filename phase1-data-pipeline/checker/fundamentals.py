"""Fundamentals loader (yfinance statements) and Trigger 3 'latest vs a year earlier' inputs."""
from __future__ import annotations
import datetime as dt
import json
import numpy as np
import pandas as pd

from . import config
from .schema import FUNDAMENTALS, T3_INPUTS, T3_BASIS_OFFICIAL, T3_BASIS_EARLY
from .warnings_ import Warning_

INCOME = {"diluted_eps": "Diluted EPS", "net_income": "Net Income", "ebitda": "EBITDA"}
BALANCE = {"total_debt": "Total Debt", "stockholders_equity": "Stockholders Equity"}


def fetch_yf_statements(ticker: str) -> dict:
    """Live pull. Returns {'Q': {'income': df, 'balance': df}, 'A': {...}, 'currency': str|None}."""
    import yfinance as yf
    tk = yf.Ticker(ticker)
    cur = None
    try:
        cur = (tk.get_info() or {}).get("financialCurrency")
    except Exception:
        pass
    return {"Q": {"income": tk.quarterly_income_stmt, "balance": tk.quarterly_balance_sheet},
            "A": {"income": tk.income_stmt, "balance": tk.balance_sheet}, "currency": cur}


def _save_raw(ticker: str, st: dict, ts: str):
    d = config.STORE / "fundamentals" / ts; d.mkdir(parents=True, exist_ok=True)
    blob = {"currency": st.get("currency")}
    for f in ("Q", "A"):
        for k in ("income", "balance"):
            df = st[f][k]
            blob[f"{f}_{k}"] = None if df is None else json.loads(df.to_json(date_format="iso"))
    (d / f"{ticker.replace('^', '_')}.json").write_text(json.dumps(blob))


def _get(df: pd.DataFrame | None, row: str, col) -> float:
    if df is None or df.empty or row not in df.index or col not in df.columns:
        return np.nan
    v = df.loc[row, col]
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def statements_to_rows(ticker: str, st: dict, fetched_at: str) -> pd.DataFrame:
    rows = []
    for f in ("Q", "A"):
        inc, bal = st[f]["income"], st[f]["balance"]
        if inc is None or inc.empty:
            continue
        for col in inc.columns:
            r = {"ticker": ticker, "freq": f, "period_end": pd.Timestamp(col).date().isoformat()}
            for k, name in INCOME.items():
                r[k] = _get(inc, name, col)
            for k, name in BALANCE.items():
                r[k] = _get(bal, name, col)   # exact same period end only; never borrow another date
            r["currency"] = st.get("currency"); r["fetched_at"] = fetched_at
            if all(pd.isna(r[k]) for k in list(INCOME) + list(BALANCE)):
                continue
            rows.append(r)
    return pd.DataFrame(rows, columns=FUNDAMENTALS)


def _pair(g: pd.DataFrame, lag_days: tuple[int, int]):
    """Latest period with net income, and the period ~1 year before it."""
    g = g.dropna(subset=["net_income"]).sort_values("period_end", ascending=False)
    if g.empty:
        return None, None
    cur = g.iloc[0]
    c = pd.Timestamp(cur.period_end)
    for _, r in g.iloc[1:].iterrows():
        dd = (c - pd.Timestamp(r.period_end)).days
        if lag_days[0] <= dd <= lag_days[1]:
            return cur, r
    return cur, None


def _side(x, ann):
    """Per-period metrics plus the reason each one is undefined ('' = defined)."""
    if x is None:
        return dict(eps=np.nan, roe=np.nan, lev=np.nan, pe=None, r_eps="no_prior_period",
                    r_roe="no_prior_period", r_lev="no_prior_period")
    eps = x.diluted_eps
    r_eps = "eps_missing" if pd.isna(eps) else ""
    ni, eq = x.net_income, x.stockholders_equity
    r_roe = ("net_income_missing" if pd.isna(ni) else "equity_missing" if pd.isna(eq)
             else "equity_not_positive" if eq <= 0 else "")
    roe = ni * ann / eq if r_roe == "" else np.nan
    debt, eb = x.total_debt, x.ebitda
    r_lev = ("total_debt_missing" if pd.isna(debt) else "ebitda_missing" if pd.isna(eb)
             else "ebitda_not_positive" if eb <= 0 else "")
    lev = debt / (eb * ann) if r_lev == "" else np.nan
    return dict(eps=eps, roe=roe, lev=lev, pe=x.period_end, r_eps=r_eps, r_roe=r_roe, r_lev=r_lev)


def t3_inputs(fund: pd.DataFrame) -> pd.DataFrame:
    """Latest vs a year earlier. Official basis = annual (FY vs prior FY); the quarterly comparison is
    published only as an early warning. No pass/fail: each test is `evaluable` or `not_evaluable` (+ reason);
    Phase 2 applies the thresholds and the 2-of-evaluable count."""
    out = []
    for t, g in fund.groupby("ticker", sort=True):
        for basis, freq, ann in ((T3_BASIS_OFFICIAL, "A", 1.0), (T3_BASIS_EARLY, "Q", 4.0)):
            cur, pri = _pair(g[g.freq == freq], (330, 400))
            if cur is None:
                continue
            a, b = _side(cur, ann), _side(pri, ann)
            # EPS % change: needs both EPS and a positive prior EPS
            r_eps = a["r_eps"] or b["r_eps"] or ("prior_eps_not_positive" if b["eps"] <= 0 else "")
            r_roe = a["r_roe"] or b["r_roe"]
            r_lev = a["r_lev"] or b["r_lev"]
            r = {"ticker": t, "basis": basis, "official": basis == T3_BASIS_OFFICIAL,
                 "period_end": a["pe"], "prior_period_end": b["pe"],
                 "eps": a["eps"], "eps_prior": b["eps"],
                 "eps_change": a["eps"] / b["eps"] - 1 if r_eps == "" else np.nan,
                 "roe": a["roe"], "roe_prior": b["roe"],
                 "roe_change_pts": (a["roe"] - b["roe"]) * 100 if r_roe == "" else np.nan,
                 "debt_ebitda": a["lev"], "debt_ebitda_prior": b["lev"],
                 "debt_ebitda_change": a["lev"] - b["lev"] if r_lev == "" else np.nan}
            for k, reason in (("eps", r_eps), ("roe", r_roe), ("debt_ebitda", r_lev)):
                r[f"{k}_status"] = "evaluable" if reason == "" else "not_evaluable"
                r[f"{k}_reason"] = reason
            r["n_evaluable"] = sum(r[f"{k}_status"] == "evaluable" for k in ("eps", "roe", "debt_ebitda"))
            for c in ("filing_date", "filing_form", "filing_date_source", "prior_filing_date",
                      "prior_filing_form", "prior_filing_date_source"):
                r[c] = None   # filled by sec.attach_filing_dates
            out.append(r)
    return pd.DataFrame(out, columns=T3_INPUTS)


def load_fundamentals(tickers=None, run_date: dt.date | None = None, live: bool = True,
                      fetcher=fetch_yf_statements, filing_dates: bool = True, sec_earnings_fallback="default"):
    if sec_earnings_fallback == "default":
        from .sec import yf_earnings_date
        sec_earnings_fallback = yf_earnings_date if live else None
    tickers = tickers or config.SLEEVE
    run_date = run_date or dt.date.today()
    warns, frames = [], []
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    fetched_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for t in tickers:
        df = None
        if live:
            try:
                st = fetcher(t)
                _save_raw(t, st, ts)
                df = statements_to_rows(t, st, fetched_at)
            except Exception as e:
                warns.append(Warning_("FETCH_FAILED", "warn", "fundamentals",
                                      f"{t}: yfinance statements failed: {type(e).__name__}: {str(e)[:150]}",
                                      ticker=t, triggers=["T3"]))
        if (df is None or df.empty):
            df = _from_cache(t, exclude=ts)
            if df is not None and not df.empty:
                warns.append(Warning_("FALLBACK_SOURCE", "warn", "fundamentals",
                                      f"{t}: using cached statements", ticker=t, triggers=["T3"]))
        if df is None or df.empty:
            warns.append(Warning_("FUNDAMENTALS_MISSING", "error", "fundamentals",
                                  f"{t}: no fundamentals available", ticker=t, triggers=["T3"]))
            continue
        frames.append(df)
    fund = (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=FUNDAMENTALS))
    fund = fund.sort_values(["ticker", "freq", "period_end"]).reset_index(drop=True)
    t3 = t3_inputs(fund)
    if filing_dates:
        from .sec import attach_filing_dates
        t3, fw, _ = attach_filing_dates(t3, live=live, earnings_fallback=sec_earnings_fallback)
        t3 = t3[T3_INPUTS]
        warns += fw
    for t in tickers:
        g = fund[(fund.ticker == t) & (fund.freq == "Q")]
        if len(g):
            last = pd.Timestamp(g.period_end.max()).date()
            age = (run_date - last).days
            if age > config.STALE_FUNDAMENTALS_DAYS:
                warns.append(Warning_("STALE", "warn", "fundamentals",
                                      f"{t}: latest quarter {last} is {age} days old "
                                      f"(threshold {config.STALE_FUNDAMENTALS_DAYS})", ticker=t,
                                      triggers=["T3"], last_date=str(last),
                                      detail={"age_days": age, "threshold": config.STALE_FUNDAMENTALS_DAYS}))
        for basis in (T3_BASIS_OFFICIAL, T3_BASIS_EARLY):
            r = t3[(t3.ticker == t) & (t3.basis == basis)]
            if not len(fund[fund.ticker == t]):
                continue
            ne = [] if r.empty else [f"{k} ({r[k + '_reason'].iloc[0]})" for k in ("eps", "roe", "debt_ebitda")
                                     if r[k + "_status"].iloc[0] == "not_evaluable"]
            if r.empty or ne:
                official = basis == T3_BASIS_OFFICIAL
                warns.append(Warning_("INSUFFICIENT_HISTORY", "warn" if official else "info", "fundamentals",
                                      f"{t} ({basis}{'' if official else ', informational'}): not evaluable: "
                                      + (", ".join(ne) if ne else "no comparable period"),
                                      ticker=t, triggers=["T3"],
                                      last_date=None if r.empty else r.period_end.iloc[0],
                                      detail={"basis": basis, "official": official, "not_evaluable": ne}))
    return fund, t3, warns


def _from_cache(ticker: str, exclude: str):
    base = config.STORE / "fundamentals"
    if not base.exists():
        return None
    for d in sorted(base.iterdir(), reverse=True):
        if d.name == exclude:
            continue
        p = d / f"{ticker.replace('^', '_')}.json"
        if p.exists():
            blob = json.loads(p.read_text())
            st = {"currency": blob.get("currency")}
            for f in ("Q", "A"):
                st[f] = {k: (pd.DataFrame(blob[f"{f}_{k}"]) if blob.get(f"{f}_{k}") else None)
                         for k in ("income", "balance")}
                for k in ("income", "balance"):
                    if st[f][k] is not None:
                        st[f][k].columns = pd.to_datetime(st[f][k].columns)
            return statements_to_rows(ticker, st, f"cache:{d.name}")
    return None
