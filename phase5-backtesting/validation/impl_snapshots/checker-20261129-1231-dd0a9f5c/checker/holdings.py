"""Holdings input: Section B lines + Section A total. Strict validation, no guessing."""
from __future__ import annotations
import datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd

from . import config
from .schema import HOLDINGS_INPUT, HOLDINGS_INPUT_OPTIONAL, HOLDINGS
from .warnings_ import Warning_

CASH = "CASH"
SECTION_A_TOTAL = "SECTION_A_TOTAL"


class HoldingsError(ValueError):
    pass


def read_holdings(path: str | Path) -> pd.DataFrame:
    """Read and validate the input CSV. Raises HoldingsError listing every problem found."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False, comment="#")
    errs = []
    cols = [c.strip() for c in raw.columns]
    if cols[:len(HOLDINGS_INPUT)] != HOLDINGS_INPUT or any(c not in HOLDINGS_INPUT_OPTIONAL for c in cols[len(HOLDINGS_INPUT):]):
        raise HoldingsError(f"header must be {','.join(HOLDINGS_INPUT)}[,note]; got {','.join(cols)}")
    raw.columns = cols
    raw = raw.apply(lambda s: s.str.strip())
    if raw.empty:
        raise HoldingsError("no rows")
    df = pd.DataFrame({"as_of": raw.as_of, "section": raw.section.str.upper(), "ticker": raw.ticker.str.upper(),
                       "note": raw["note"] if "note" in raw.columns else ""})
    for c in ("shares", "market_value_usd"):
        num = pd.to_numeric(raw[c].replace("", np.nan), errors="coerce")
        bad = raw[c].ne("") & num.isna()
        for i in raw.index[bad]:
            errs.append(f"row {i+2}: {c} '{raw.at[i, c]}' is not a number")
        df[c] = num.astype(float)
    try:
        dates = pd.to_datetime(df.as_of, format="%Y-%m-%d")
        if dates.nunique() != 1:
            errs.append(f"as_of must be the same on every row; got {sorted(df.as_of.unique())}")
    except (ValueError, TypeError):
        errs.append("as_of must be YYYY-MM-DD")
    for i, r in df.iterrows():
        n = i + 2
        if r.section not in ("A", "B"):
            errs.append(f"row {n}: section must be A or B, got '{r.section}'")
        elif r.section == "B" and r.ticker not in config.SECTION_B_TICKERS + [CASH]:
            errs.append(f"row {n}: '{r.ticker}' is not a Section B ticker (allowed: "
                        f"{', '.join(config.SECTION_B_TICKERS + [CASH])})")
        elif r.section == "A" and r.ticker != SECTION_A_TOTAL:
            errs.append(f"row {n}: Section A takes only one {SECTION_A_TOTAL} row (the checker never trades A)")
        if pd.isna(r.shares) and pd.isna(r.market_value_usd):
            errs.append(f"row {n}: give shares or market_value_usd")
        for c in ("shares", "market_value_usd"):
            if pd.notna(r[c]) and r[c] < 0:
                errs.append(f"row {n}: {c} is negative (no shorting / leverage)")
        if r.ticker in (CASH, SECTION_A_TOTAL) and pd.notna(r.shares):
            errs.append(f"row {n}: {r.ticker} takes market_value_usd, not shares")
    dup = df[df.duplicated(["section", "ticker"], keep=False)]
    if len(dup):
        errs.append(f"duplicate rows for {sorted(set(dup.section + ':' + dup.ticker))}")
    if (df.section == "A").sum() > 1:
        errs.append("more than one Section A row")
    if (df.section == "B").sum() == 0:
        errs.append("no Section B rows")
    if errs:
        raise HoldingsError("; ".join(errs))
    return df


def value_holdings(h: pd.DataFrame, prices: pd.DataFrame, run_date: dt.date):
    """Fill market value from shares × latest close when missing. Returns (holdings, warnings)."""
    warns = []
    last = (prices.dropna(subset=["close"]).sort_values("date").groupby("ticker").tail(1)
            .set_index("ticker")) if len(prices) else pd.DataFrame()
    out = []
    for _, r in h.iterrows():
        row = dict(as_of=r.as_of, section=r.section, ticker=r.ticker, shares=r.shares, price=np.nan,
                   price_date=None, market_value_usd=r.market_value_usd, value_source="input",
                   note=r.get("note", ""))
        if pd.notna(r.shares) and r.ticker in last.index:
            px = float(last.at[r.ticker, "close"]); pdt = last.at[r.ticker, "date"].date()
            row.update(price=px, price_date=pdt.isoformat())
            implied = r.shares * px
            if pd.isna(r.market_value_usd):
                row.update(market_value_usd=implied, value_source="shares_x_close")
            elif implied > 0 and abs(r.market_value_usd / implied - 1) > 0.01:
                warns.append(Warning_("HOLDINGS_MISMATCH", "warn", "holdings",
                                      f"{r.ticker}: market_value_usd {r.market_value_usd:,.2f} differs from "
                                      f"shares × close {implied:,.2f} by >1% (kept input value)",
                                      ticker=r.ticker, triggers=["baseline"], last_date=pdt.isoformat()))
            from .checks import business_days_old
            age = business_days_old(pdt, run_date)
            if age > config.STALE_PRICE_BDAYS:
                warns.append(Warning_("HOLDINGS_PRICE_STALE", "warn", "holdings",
                                      f"{r.ticker}: valued with a close from {pdt} ({age} business days old)",
                                      ticker=r.ticker, triggers=["baseline"], last_date=pdt.isoformat(),
                                      detail={"age_business_days": age}))
        elif pd.notna(r.shares) and pd.isna(r.market_value_usd):
            warns.append(Warning_("HOLDINGS_INVALID", "error", "holdings",
                                  f"{r.ticker}: shares given but no price available to value them",
                                  ticker=r.ticker, triggers=["baseline"]))
        out.append(row)
    df = pd.DataFrame(out)
    for s in ("A", "B"):
        m = df.section == s
        tot = df.loc[m, "market_value_usd"].sum(min_count=1)
        df.loc[m, "weight_in_section"] = df.loc[m, "market_value_usd"] / tot if tot and tot > 0 else np.nan
    return df[HOLDINGS], warns


def build_model_holdings(prices: pd.DataFrame, path=None) -> tuple[pd.DataFrame, dict]:
    """MODEL portfolio (Section B does not exist until the 2028 deposit): PRD §2 target weights on $150,000,
    shares = floor(target value / latest close), leftover -> CASH. Section A = 2027 deposit at cost.
    Writes the input-format CSV (with a `note` column) and returns (frame, info)."""
    path = path or config.MODEL_HOLDINGS
    last = prices.dropna(subset=["close"]).sort_values("date").groupby("ticker").tail(1).set_index("ticker")
    missing = [t for t in config.SECTION_B_TARGETS if t not in last.index]
    if missing:
        raise HoldingsError(f"cannot build model holdings: no close for {missing}")
    asof = max(last.loc[list(config.SECTION_B_TARGETS), "date"]).date().isoformat()
    rows, spent = [], 0.0
    for t, w in config.SECTION_B_TARGETS.items():
        px = float(last.at[t, "close"]); pdt = last.at[t, "date"].date().isoformat()
        sh = int(np.floor(config.SECTION_B_DEPOSIT * w / px))
        mv = round(sh * px, 2); spent += mv
        rows.append(dict(as_of=asof, section="B", ticker=t, shares=sh, market_value_usd=mv,
                         note=f"MODEL: target {w:.1%} of $150,000; floor(target/close {px:.2f} on {pdt})"))
    rows.append(dict(as_of=asof, section="B", ticker=CASH, shares=None,
                     market_value_usd=round(config.SECTION_B_DEPOSIT - spent, 2),
                     note="MODEL: leftover cash from rounding shares down"))
    rows.append(dict(as_of=asof, section="A", ticker=SECTION_A_TOTAL, shares=None,
                     market_value_usd=config.SECTION_A_MODEL_VALUE,
                     note="MODEL: Section A = 2027 deposit at cost (IPS); read-only total for T5; not a market value"))
    df = pd.DataFrame(rows, columns=HOLDINGS_INPUT + HOLDINGS_INPUT_OPTIONAL)
    df["shares"] = df["shares"].astype("Int64")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write("# MODEL PORTFOLIO - not real holdings. Section B starts with the 2028 deposit. "
                "Regenerated by `python -m checker.pipeline` (default run) from the latest closes.\n")
        df.to_csv(f, index=False)
    return df, {"as_of": asof, "cash_usd": round(config.SECTION_B_DEPOSIT - spent, 2)}
