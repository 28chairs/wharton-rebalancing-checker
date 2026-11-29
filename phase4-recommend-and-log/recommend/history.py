"""Historical replay (simulation) of the full checker: Phase 1 data -> trigger_engine (Phase 2)
-> optimize (Phase 3) -> recommend (Phase 4), month by month, holdings carried forward.

    python -m recommend replay            # 1996-01..2026-09, writes the replay log + CSV (one command)

What runs when
  Every month from ``start`` to ``end`` is evaluated by the trigger engine (its state is carried,
  as in live use). A Phase 4 run is recorded at every quarter-end data month and at every other
  month where a trigger changes state (fired / released). Months with neither make no trades
  and are not logged; holdings just drift with prices.

Data (never invented: a missing input leaves the trigger skipped, recorded in the row)
  T1  Phase 1 store/signals_monthly.csv (^GSPC close, 52-week high, 10-month MA), via
      trigger_engine.phase1.inputs_for_month.
  T4  Phase 1 signals_monthly.csv French relative P/B columns (official T4 source; never nowcast).
  T2  Phase 1 spmo_return / sp500_return where present (SPMO from 2015-11). Before that, with
      proxies on (default), the research data layer's spliced series (backtest/data.py
      build_long: MOM = French BIG HiPRIOR, MKT = SPY from 1993-03). With --no-proxies T2 is skipped.
  T3  No point-in-time fundamentals history exists (Phase 1 t3_inputs.csv holds only the latest
      fiscal years), so T3 is skipped in every replay month.
  T5  Scheduled only in January 2029-2033, so "not scheduled" throughout 1996-2026.
  T6  Glide starts Q4 2030, so "not scheduled"; Phase 3 targets are the IPS mix plus triggers.
  Prices (total-return levels, month-end): Phase 1 snapshots/latest/monthly.csv adj_close where
      the ticker trades. Before a ticker's first Phase 1 month the level is back-extended with the
      research spliced return series (SPMO<-MOM, QUAL<-QUAL (French BIG HiOP), SGOV<-CASH (French
      RF, BIL from 2007-07), growth names<-GRO (French BusEq, QQQ from 1999-04)). Rows record
      which tickers were priced by proxy. With --no-proxies a ticker with no real price is not
      held (its target weight is redistributed pro rata by holding it at zero... see below).

Portfolio
  Starts with a notional $150,000 at IPS target weights at the end of the month before ``start``
  (whole shares; leftover is cash), the same rule as Phase 1's MODEL 150k file. Each recorded
  run's trades are applied in full at that month-end level (simulation: auto-approved
  'replay-auto', never executed). Dividends are inside the total-return levels; no trading costs.
"""
from __future__ import annotations

import calendar
import importlib.util
import math
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Phase4Config
from .contract import Holdings, Position, UNIVERSE, IPS_TARGETS
from .decision_log import MODE_REPLAY, DecisionLog, export_phase6
from .trades import build_trade_plan

CHECKER = Path(__file__).resolve().parent.parent
WHARTON = CHECKER.parent
BACKTEST = WHARTON / "backtest"
DEFAULT_REPLAY_LOG = Path(__file__).resolve().parent / "replay" / "decision_log_replay_1996_2026.jsonl"
DEFAULT_REPLAY_CSV = "decision_log_replay_1996_2026.csv"
PHASE1_MONTHLY = CHECKER / "snapshots" / "latest" / "monthly.csv"
PHASE1_SIGNALS = CHECKER / "store" / "signals_monthly.csv"
START_VALUE = 150_000.0

# research spliced series used to back-extend each ticker before its first Phase 1 month
PROXY_SERIES = {"SPMO": "MOM", "QUAL": "QUAL", "SGOV": "CASH"}   # growth names -> "GRO"
PROXY_LABEL = {"MOM": "French BIG HiPRIOR (research MOM)", "QUAL": "French BIG HiOP (research QUAL)",
               "CASH": "French RF / BIL (research CASH)", "GRO": "French BusEq / QQQ (research GRO)"}
NY = ZoneInfo("America/New_York")


def _month_end(m: str) -> date:
    y, mo = map(int, m.split("-"))
    return date(y, mo, calendar.monthrange(y, mo)[1])


def _months(start: str, end: str) -> list[str]:
    y, m = map(int, start.split("-"))
    out = []
    while f"{y:04d}-{m:02d}" <= end:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _prev_month(m: str) -> str:
    y, mo = map(int, m.split("-"))
    return f"{y - 1:04d}-12" if mo == 1 else f"{y:04d}-{mo - 1:02d}"


def load_research_layer():
    """Import the research data layer (backtest/load.py + data.py) read-only: no bytecode is
    written under backtest/, and the temporary module names are removed afterwards."""
    old_bc, old_path = sys.dont_write_bytecode, list(sys.path)
    saved = {k: sys.modules.get(k) for k in ("load", "data", "engine", "configs")}
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(BACKTEST))
    try:
        mods = {}
        for name in ("load", "data", "engine", "configs"):
            spec = importlib.util.spec_from_file_location(name, BACKTEST / f"{name}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
            mods[name] = mod
        return mods
    finally:
        sys.dont_write_bytecode = old_bc
        sys.path[:] = old_path
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


@dataclass
class PriceBook:
    levels: dict[str, dict[str, float]]              # month -> ticker -> total-return level
    proxy: dict[str, dict[str, str]]                  # month -> ticker -> proxy label (proxy months only)
    missing: dict[str, list[str]] = field(default_factory=dict)   # month -> tickers with no price at all


def build_price_book(months: list[str], research_df, use_proxies: bool = True,
                     phase1_monthly: Path = PHASE1_MONTHLY) -> PriceBook:
    import csv
    real: dict[str, dict[str, float]] = {}
    with open(phase1_monthly, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["ticker"] in UNIVERSE and r["adj_close"]:
                real.setdefault(r["ticker"], {})[r["month"]] = float(r["adj_close"])
    levels = {m: {} for m in months}
    proxy = {m: {} for m in months}
    missing: dict[str, list[str]] = {}
    rmonths = {str(p): i for i, p in enumerate(research_df.index)}
    for tk in UNIVERSE:
        series = real.get(tk, {})
        first = min(series) if series else None
        src = PROXY_SERIES.get(tk, "GRO")
        for m in months:
            if m in series:
                levels[m][tk] = series[m]
        if first is None or not use_proxies:
            continue
        # back-extend: L(m-1) = L(m) / (1 + r_proxy(m)) for every month m <= first
        lvl, m = series[first], first
        while True:
            pm = _prev_month(m)
            if pm < months[0]:
                break
            r = research_df[src].iloc[rmonths[m]] if m in rmonths else float("nan")
            if r is None or (isinstance(r, float) and math.isnan(r)):
                break   # proxy series has a gap: stop (earlier months stay unpriced)
            lvl = lvl / (1.0 + float(r))
            m = pm
            if m in levels:
                levels[m][tk] = lvl
                proxy[m][tk] = PROXY_LABEL[src]
    for m in months:
        miss = [tk for tk in UNIVERSE if tk not in levels[m]]
        if miss:
            missing[m] = miss
    return PriceBook(levels, proxy, missing)


def _ts(asof: str) -> str:
    d = date.fromisoformat(asof)
    off = datetime(d.year, d.month, d.day, 16, tzinfo=NY).strftime("%z")
    return f"{asof}T16:00:00{off[:3]}:{off[3:]}"


@dataclass
class ReplayResult:
    log_path: Path
    csv_path: Path | None
    runs: int
    months: int
    values: dict[str, float]                 # month -> Section B value at month-end (before trades)
    sgov_weight: dict[str, float]            # month -> SGOV weight after that month's trades
    state_changes: list[tuple[str, str, str]]   # (month, trigger, status) for fired/released
    skipped: dict[str, list[str]]            # trigger -> months skipped
    proxies: dict[str, tuple[str, str]]      # ticker -> (first, last) month priced by proxy
    t2_proxy_months: tuple[str, str] | None
    runtime_s: float


def run_replay(start: str = "1996-01", end: str = "2026-09", *, log_path: Path = DEFAULT_REPLAY_LOG,
               csv_dir: Path | None = None, csv_name: str = DEFAULT_REPLAY_CSV, use_proxies: bool = True,
               overwrite: bool = False, cfg: Phase4Config | None = None, start_value: float = START_VALUE,
               progress=None) -> ReplayResult:
    t0 = time.time()
    if str(CHECKER) not in sys.path:
        sys.path.insert(0, str(CHECKER))
    from trigger_engine.config import load_config
    from trigger_engine.engine import evaluate
    from trigger_engine.inputs import HoldingsInputs, MomentumInputs
    from trigger_engine.phase1 import inputs_for_month, load_signals_monthly
    from optimize import build_targets
    from optimize.adapters import states_from_engine, to_phase4_targets
    from .adapters import build_run_input

    cfg = cfg or Phase4Config()
    log_path = Path(log_path)
    if log_path.exists():
        if not overwrite:
            raise FileExistsError(f"{log_path} exists; pass overwrite=True / --overwrite to rebuild it "
                                  "from scratch (the replay is deterministic)")
        log_path.unlink()
    log = DecisionLog(log_path, mode=MODE_REPLAY)

    research = load_research_layer()
    rdf = research["data"].build_long()
    rmon = {str(p): i for i, p in enumerate(rdf.index)}
    rows = load_signals_monthly(PHASE1_SIGNALS)
    tcfg = load_config()
    months = _months(start, end)
    book = build_price_book([_prev_month(start)] + months, rdf, use_proxies)

    # notional start portfolio at IPS weights, end of the month before `start`
    m0 = _prev_month(start)
    px0 = book.levels[m0]
    positions, cash = {}, start_value
    for tk in UNIVERSE:
        p = px0.get(tk)
        sh = math.floor(IPS_TARGETS[tk] * start_value / p) if p else 0
        positions[tk] = float(sh)
        cash -= sh * p if p else 0.0

    state = None
    values, sgov_w, changes = {}, {}, []
    skipped: dict[str, list[str]] = {}
    t2_proxy: list[str] = []
    n_runs = 0
    for k, m in enumerate(months):
        px = book.levels[m]
        held = {tk: sh for tk, sh in positions.items() if sh}
        unpriced = [tk for tk in held if tk not in px]
        if unpriced:
            raise RuntimeError(f"{m}: held tickers have no price: {unpriced}")
        value = cash + sum(sh * px[tk] for tk, sh in held.items())
        values[m] = value
        dollars = {tk: positions[tk] * px[tk] for tk in UNIVERSE if tk in px}
        hin = HoldingsInputs(dollars, None, _month_end(m))
        ci = inputs_for_month(m, rows, holdings=hin)
        t2_note = None
        mom = ci.momentum
        if use_proxies and (mom is None or any(v is None for v in list(mom.spmo_returns) + list(mom.sp500_returns))):
            labels = list(mom.months) if mom and mom.months else []
            if len(labels) == 3 and all(l in rmon for l in labels):
                sp = [mom.spmo_returns[i] if mom.spmo_returns[i] is not None
                      else float(rdf["MOM"].iloc[rmon[l]]) for i, l in enumerate(labels)]
                mk = [mom.sp500_returns[i] if mom.sp500_returns[i] is not None
                      else float(rdf["MKT"].iloc[rmon[l]]) for i, l in enumerate(labels)]
                if not any(math.isnan(v) for v in sp + mk):
                    from dataclasses import replace
                    ci = replace(ci, momentum=MomentumInputs(sp, mk, labels))
                    t2_note = "research MOM (French BIG HiPRIOR) / MKT for months without Phase 1 SPMO returns"
                    t2_proxy.append(m)
        res = evaluate(ci, state, tcfg)
        state = res.state
        for tid, sig in res.signals.items():
            if sig.status == "skipped":
                skipped.setdefault(tid, []).append(m)
            if sig.status in ("fired", "released"):
                changes.append((m, tid, sig.status))
        qend = m[5:] in ("03", "06", "09", "12")
        if not (qend or res.changed):
            sgov_w[m] = positions["SGOV"] * px.get("SGOV", 0) / value if value else 0.0
            continue
        tr = build_targets(states_from_engine(res))
        targets = to_phase4_targets(tr)
        hold = {"cash": cash, "positions": {tk: {"shares": positions[tk], "price": px[tk]}
                                            for tk in UNIVERSE if tk in px}}
        sig_row = rows.get(m, {})
        run = build_run_input(res, hold, targets, data_timestamp=_ts(sig_row.get("asof_date") or
                                                                         _month_end(m).isoformat()),
                              section_a_value=None)
        plan = build_trade_plan(run, cfg)
        extra = {"month": m, "price_proxies": {tk: book.proxy[m][tk] for tk in sorted(book.proxy[m])},
                 "t2_proxy": t2_note,
                 "skipped": {tid: s.reason for tid, s in res.signals.items() if s.status == "skipped"},
                 "unpriced": book.missing.get(m, []),
                 "engine_changed": list(res.changed), "start_value": start_value,
                 "use_proxies": use_proxies}
        rid = log.record_run(run, plan, extra=extra, allow_duplicate=False)
        log.replay_approve(rid)
        n_runs += 1
        for t in plan.trades:
            positions[t.ticker] = float(t.target_shares)
        cash = plan.residual_cash
        v_after = cash + sum(positions[tk] * px[tk] for tk in UNIVERSE if positions[tk])
        sgov_w[m] = positions["SGOV"] * px["SGOV"] / v_after if v_after else 0.0
        if progress:
            progress(m, n_runs, value)

    csv_path = None
    if csv_dir is not None:
        csv_path = export_phase6(log, csv_dir, csv_name)
    prox = {}
    for m in months:
        for tk in book.proxy[m]:
            a, b = prox.get(tk, (m, m))
            prox[tk] = (min(a, m), max(b, m))
    return ReplayResult(log_path, csv_path, n_runs, len(months), values, sgov_w, changes, skipped, prox,
                        (t2_proxy[0], t2_proxy[-1]) if t2_proxy else None, time.time() - t0)


def max_drawdown(values: dict[str, float], start: str | None = None, end: str | None = None) -> tuple[float, str, str]:
    peak, peak_m, worst = -1.0, None, (0.0, "", "")
    for m in sorted(values):
        if (start and m < start) or (end and m > end):
            continue
        v = values[m]
        if v > peak:
            peak, peak_m = v, m
        dd = v / peak - 1
        if dd < worst[0]:
            worst = (dd, peak_m, m)
    return worst


__all__ = ["run_replay", "build_price_book", "load_research_layer", "max_drawdown", "DEFAULT_REPLAY_LOG",
           "DEFAULT_REPLAY_CSV", "ReplayResult"]
