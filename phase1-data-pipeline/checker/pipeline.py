"""Phase 1 entry point:  cd /workspace/wharton/checker && /workspace/venv/bin/python -m checker.pipeline

Pulls real data (yfinance, Ken French), derives series, runs data checks, and writes a snapshot to
snapshots/<run_date>/ and snapshots/latest/. Never invents values: failures become warnings.
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import shutil
from pathlib import Path
import numpy as np
import pandas as pd

from . import __version__, config, checks
from .derived import monthly_table
from .fundamentals import load_fundamentals
from .holdings import HoldingsError, read_holdings, value_holdings
from .prices import load_prices
from .schema import HOLDINGS
from .techpb import load_tech_pb
from .warnings_ import Warning_

TRIGGERS = ["baseline", "T1", "T2", "T3", "T4", "T5", "T6"]


def _num(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 6)


def _latest_summary(prices, monthly, tech, t3, holdings):
    out = {"prices": {}, "sp500_month_end": None, "t2_last3": {}, "tech_pb": {}}
    for t, g in prices.groupby("ticker"):
        r = g.sort_values("date").iloc[-1]
        out["prices"][t] = {"date": str(r.date.date()), "close": _num(r.close), "adj_close": _num(r.adj_close)}
    for flag in (True, False):
        s = monthly[(monthly.ticker == "^GSPC") & (monthly.month_complete == flag)].sort_values("month")
        if len(s):
            r = s.iloc[-1]
            out["sp500_complete_month" if flag else "sp500_current_partial_month"] = {
                "month": r.month, "asof_date": r.asof_date, "close": _num(r.close), "high_52w": _num(r.high_52w),
                "dist_52w_high": _num(r.dist_52w_high), "sma10": _num(r.sma10),
                "above_sma10": None if r.above_sma10 is None else bool(r.above_sma10)}
    out.pop("sp500_month_end")
    for t in ("SPMO", "SPY"):
        s = monthly[(monthly.ticker == t) & monthly.month_complete].sort_values("month").tail(3)
        out["t2_last3"][t] = {m: _num(v) for m, v in zip(s.month, s.ret_m)}
    for src in ("french", "nowcast_xlk_spy"):
        s = tech[tech.source == src]
        if len(s):
            r = s.iloc[-1]
            out["tech_pb"][src] = {"month": r.month, "rel_pb": _num(r.rel_pb), "z_10y": _num(r.z_10y),
                                   "chg_12m": _num(r.chg_12m)}
    out["t3_complete"] = {f"{r.ticker}:{r.basis}": bool(r.complete) for r in t3.itertuples()}
    if holdings is not None and len(holdings):
        out["holdings"] = {"as_of": holdings.as_of.iloc[0],
                           "section_b_total_usd": _num(holdings[holdings.section == "B"].market_value_usd.sum()),
                           "section_a_total_usd": _num(holdings[holdings.section == "A"].market_value_usd.sum())}
    return out


def run(run_date: dt.date | None = None, holdings_path: str | Path | None = None, live: bool = True,
        out_root: Path | None = None) -> Path:
    run_date = run_date or dt.date.today()
    out_root = Path(out_root or config.SNAPSHOTS)
    warns: list[Warning_] = []
    meta = {"run_date": run_date.isoformat(),
            "run_ts_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "pipeline_version": __version__, "datasets": {}}

    prices, w, pm = load_prices(live=live); warns += w
    warns += checks.check_prices(prices, run_date)
    monthly = monthly_table(prices, run_date)
    warns += checks.check_monthly(monthly)
    tech, w, tm = load_tech_pb(monthly, live=live); warns += w
    warns += checks.check_tech_pb(tech, run_date)
    fund, t3, w = load_fundamentals(run_date=run_date, live=live); warns += w

    hp = Path(holdings_path) if holdings_path else config.EXAMPLE_HOLDINGS
    holdings = pd.DataFrame(columns=HOLDINGS)
    try:
        h = read_holdings(hp)
        holdings, w = value_holdings(h, prices, run_date); warns += w
        if hp.resolve() == config.EXAMPLE_HOLDINGS.resolve():
            warns.append(Warning_("HOLDINGS_INVALID", "warn", "holdings",
                                  "using the EXAMPLE template holdings (PRD target allocation), not real holdings; "
                                  "pass --holdings <csv>", triggers=["baseline", "T5"]))
    except (HoldingsError, FileNotFoundError) as e:
        warns.append(Warning_("HOLDINGS_INVALID", "error", "holdings", f"{hp}: {e}", triggers=["baseline", "T5"]))

    d = out_root / run_date.isoformat()
    d.mkdir(parents=True, exist_ok=True)
    p2 = prices.copy(); p2["date"] = p2.date.dt.strftime("%Y-%m-%d")
    p2.to_csv(d / "prices_daily.csv", index=False, float_format="%.6f")
    monthly.to_csv(d / "monthly.csv", index=False, float_format="%.6f")
    fund.to_csv(d / "fundamentals.csv", index=False)
    t3.to_csv(d / "t3_inputs.csv", index=False, float_format="%.6f")
    tech.to_csv(d / "tech_pb.csv", index=False, float_format="%.6f")
    holdings.to_csv(d / "holdings.csv", index=False, float_format="%.2f")
    wl = [x.to_dict() for x in warns]
    (d / "warnings.json").write_text(json.dumps(wl, indent=1, default=str))

    ready = {t: True for t in TRIGGERS}
    for x in warns:
        if x.severity != "error":
            continue
        for t in x.triggers:
            if t == "T3" and x.ticker:      # one name's missing fundamentals doesn't block T3 for the others
                continue
            ready[t] = False
    t3_ready = {r.ticker: bool(r.complete) for r in t3[t3.basis == "quarterly_yoy"].itertuples()}
    t3_ready_annual = {r.ticker: bool(r.complete) for r in t3[t3.basis == "annual"].itertuples()}
    meta["datasets"] = {
        "prices": {"last_date": str(prices.date.max().date()) if len(prices) else None,
                   "rows": len(prices), "sources": pm["sources"], "raw_file": pm["raw_file"]},
        "monthly": {"last_complete_month": monthly[monthly.month_complete].month.max() if len(monthly) else None,
                    "rows": len(monthly)},
        "fundamentals": {"rows": len(fund), "latest_quarter_by_ticker":
                         fund[fund.freq == "Q"].groupby("ticker").period_end.max().to_dict()},
        "tech_pb": {**tm, "last_month": tech.month.iloc[-1] if len(tech) else None, "rows": len(tech)},
        "holdings": {"path": str(hp), "rows": len(holdings),
                     "as_of": holdings.as_of.iloc[0] if len(holdings) else None},
    }
    meta["trigger_data_ready"] = ready
    meta["t3_ready_by_ticker"] = {"quarterly_yoy": t3_ready, "annual": t3_ready_annual}
    meta["warning_counts"] = {s: sum(1 for x in warns if x.severity == s) for s in ("error", "warn", "info")}
    files = ["prices_daily.csv", "monthly.csv", "fundamentals.csv", "t3_inputs.csv", "tech_pb.csv",
             "holdings.csv", "warnings.json", "latest.json", "manifest.json"]
    meta["files"] = files
    (d / "latest.json").write_text(json.dumps(_latest_summary(prices, monthly, tech, t3, holdings),
                                              indent=1, default=str))
    (d / "manifest.json").write_text(json.dumps(meta, indent=1, default=str))
    latest = out_root / "latest"
    if latest.exists():
        shutil.rmtree(latest)
    shutil.copytree(d, latest)
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--holdings", help="holdings CSV (default: examples/holdings_example.csv)")
    ap.add_argument("--run-date", help="YYYY-MM-DD (default: today)")
    ap.add_argument("--offline", action="store_true", help="no network; use store/raw cache only")
    ap.add_argument("--out", help="snapshot root (default: snapshots/)")
    a = ap.parse_args(argv)
    rd = dt.date.fromisoformat(a.run_date) if a.run_date else None
    d = run(rd, a.holdings, live=not a.offline, out_root=a.out)
    m = json.loads((d / "manifest.json").read_text())
    print(f"snapshot: {d}")
    print("trigger_data_ready:", m["trigger_data_ready"])
    print("warnings:", m["warning_counts"])
    for x in json.loads((d / "warnings.json").read_text()):
        if x["severity"] != "info":
            print(f"  [{x['severity']}] {x['code']} {x['message']}")


if __name__ == "__main__":
    main()
