"""Daily price loader: yfinance live pull -> store/raw cache -> research file fallback.

Never fills missing values. Returns a long DataFrame with schema.PRICES_DAILY columns.
"""
from __future__ import annotations
import datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd

from . import config
from .schema import PRICES_DAILY
from .warnings_ import Warning_


def _raw_dir() -> Path:
    d = config.STORE / "prices"
    d.mkdir(parents=True, exist_ok=True)
    return d


def fetch_yfinance(tickers: list[str]) -> pd.DataFrame:
    """Live pull of full daily history. Returns long frame (date,ticker,close,adj_close,volume)."""
    import yfinance as yf
    d = yf.download(tickers, period="max", auto_adjust=False, actions=False,
                    progress=False, threads=True, group_by="column")
    if d is None or d.empty:
        return pd.DataFrame(columns=PRICES_DAILY[:-1])
    out = []
    for t in tickers:
        try:
            sub = pd.DataFrame({"close": d["Close"][t], "adj_close": d["Adj Close"][t],
                                "volume": d["Volume"][t]})
        except KeyError:
            continue
        sub = sub.dropna(subset=["close", "adj_close"], how="all")
        if sub.empty:
            continue
        sub.index = pd.to_datetime(sub.index).tz_localize(None).normalize()
        sub = sub.rename_axis("date").reset_index()
        sub.insert(1, "ticker", t)
        out.append(sub)
    if not out:
        return pd.DataFrame(columns=PRICES_DAILY[:-1])
    return pd.concat(out, ignore_index=True)


def save_raw(df: pd.DataFrame) -> Path:
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    p = _raw_dir() / f"yf_prices_{ts}.csv"
    df.to_csv(p, index=False)
    return p


def latest_cache(ticker: str) -> tuple[pd.DataFrame, Path] | tuple[None, None]:
    for p in sorted(_raw_dir().glob("yf_prices_*.csv"), reverse=True):
        df = pd.read_csv(p, parse_dates=["date"])
        sub = df[df.ticker == ticker]
        if not sub.empty:
            return sub, p
    return None, None


def research_file(ticker: str) -> pd.DataFrame | None:
    """/workspace/wharton/data/yf_close.csv holds yfinance auto-adjusted closes (adj only)."""
    p = config.RESEARCH_DATA / "yf_close.csv"
    if not p.exists():
        return None
    w = pd.read_csv(p, index_col=0, parse_dates=True)
    if ticker not in w.columns:
        return None
    s = w[ticker].dropna()
    if s.empty:
        return None
    df = pd.DataFrame({"date": s.index, "ticker": ticker,
                       "close": s.values if ticker == "^GSPC" else np.nan,  # index: adj == close
                       "adj_close": s.values, "volume": np.nan})
    return df


def load_prices(tickers: list[str] | None = None, live: bool = True,
                fetcher=fetch_yfinance) -> tuple[pd.DataFrame, list[Warning_], dict]:
    tickers = tickers or config.PRICE_TICKERS
    warns: list[Warning_] = []
    meta = {"raw_file": None, "sources": {}}
    got = pd.DataFrame(columns=PRICES_DAILY[:-1])
    if live:
        try:
            got = fetcher(tickers)
            if not got.empty:
                meta["raw_file"] = str(save_raw(got))
        except Exception as e:  # network / API failure: say so, then fall back
            warns.append(Warning_("FETCH_FAILED", "warn", "prices",
                                  f"yfinance price pull failed: {type(e).__name__}: {str(e)[:200]}",
                                  triggers=["baseline", "T1", "T2"]))
            got = pd.DataFrame(columns=PRICES_DAILY[:-1])
    frames = []
    if not got.empty:
        g = got.copy(); g["source"] = "yfinance"; frames.append(g)
    have = set(got.ticker.unique()) if not got.empty else set()
    for t in tickers:
        if t in have:
            meta["sources"][t] = "yfinance"
            continue
        if live:
            warns.append(Warning_("FETCH_FAILED", "warn", "prices", f"no live yfinance data for {t}",
                                  ticker=t, triggers=config.TICKER_TRIGGERS.get(t, [])))
        sub, p = latest_cache(t)
        if sub is not None:
            sub = sub.copy(); sub["source"] = "yfinance-cache"; frames.append(sub)
            meta["sources"][t] = f"yfinance-cache:{p.name}"
            warns.append(Warning_("FALLBACK_SOURCE", "warn", "prices",
                                  f"{t}: using cached pull {p.name}", ticker=t,
                                  triggers=config.TICKER_TRIGGERS.get(t, []),
                                  last_date=str(sub.date.max().date())))
            continue
        sub = research_file(t)
        if sub is not None:
            sub["source"] = "research-file"; frames.append(sub)
            meta["sources"][t] = "research-file"
            warns.append(Warning_("FALLBACK_SOURCE", "warn", "prices",
                                  f"{t}: using research file yf_close.csv (adjusted close only)",
                                  ticker=t, triggers=config.TICKER_TRIGGERS.get(t, []),
                                  last_date=str(sub.date.max().date())))
            continue
        meta["sources"][t] = None
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=PRICES_DAILY)
    df["date"] = pd.to_datetime(df["date"])
    for c in ["close", "adj_close", "volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df = df[PRICES_DAILY].sort_values(["date", "ticker"]).reset_index(drop=True)
    return df, warns, meta
