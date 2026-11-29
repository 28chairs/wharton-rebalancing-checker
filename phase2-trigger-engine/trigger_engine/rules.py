"""T1-T6 as pure, deterministic rule functions.

Each rule takes (inputs, prior state, config, as_of) and returns a
RuleOutcome(result, state). Rules never mutate their arguments, never read the
clock, and never do I/O. All thresholds come from the Config object.

Reason strings are factual descriptions of the inputs and the rule outcome.
They are not tax or investment advice.
"""
from __future__ import annotations

import calendar as _cal
import datetime as dt
import math
from dataclasses import dataclass, field, replace
from typing import Any, Dict, Mapping, Optional

from .config import Config, _quarter_index
from .inputs import (FundamentalsInput, HoldingsInputs, MarketInputs, MomentumInputs,
                     TechValuationInputs)
from .state import (T1_DEFENSIVE, T1_ESCALATED, T1_NORMAL, T1State, T2State, T3Cut,
                    T3State, T4State)

# ---- statuses ---------------------------------------------------------------
FIRED = "fired"                  # newly triggered (or escalated) this run
ACTIVE = "active"                # still in effect from an earlier run
RELEASED = "released"            # ended this run (redeploy / hold over / restore)
NOT_FIRED = "not_fired"          # evaluated, condition not met
WATCH = "watch"                  # T5 watch flag (no trade)
PENDING_REVIEW = "pending_review"  # T3 fired but waiting for the human gate
SKIPPED = "skipped"              # missing or stale input; state left unchanged
NOT_SCHEDULED = "not_scheduled"  # not this trigger's turn on the calendar
STATUSES = (FIRED, ACTIVE, RELEASED, NOT_FIRED, WATCH, PENDING_REVIEW, SKIPPED, NOT_SCHEDULED)


@dataclass(frozen=True)
class TriggerResult:
    trigger: str                      # "T1".."T6"
    status: str                       # one of STATUSES
    active: bool                      # True if it adjusts targets after this run
    state_changed: bool               # True if its state changed this run
    reason: str                       # human-readable, factual
    values: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"trigger": self.trigger, "status": self.status, "active": self.active,
                "state_changed": self.state_changed, "reason": self.reason, "values": self.values}


@dataclass(frozen=True)
class RuleOutcome:
    result: TriggerResult
    state: Any


# ---- helpers ----------------------------------------------------------------
def _ge(a: float, b: float, tol: float) -> bool:
    return a >= b - tol


def _gt(a: float, b: float, tol: float) -> bool:
    return a > b + tol


def _lt(a: float, b: float, tol: float) -> bool:
    return a < b - tol


def _pct(x: Optional[float], nd: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:.{nd}f}%"


def is_month_end(d: dt.date) -> bool:
    return d.day == _cal.monthrange(d.year, d.month)[1]


def is_quarter_end(d: dt.date, cfg: Config) -> bool:
    return is_month_end(d) and d.month in cfg.calendar.quarter_end_months


def month_label(d: dt.date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def add_months(label: str, n: int) -> str:
    y, m = map(int, label.split("-"))
    k = y * 12 + (m - 1) + n
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def months_between(start_label: str, d: dt.date) -> int:
    y, m = map(int, start_label.split("-"))
    return (d.year * 12 + d.month) - (y * 12 + m)


def _stale(data_date: Optional[dt.date], as_of: dt.date, cfg: Config) -> Optional[str]:
    """Return a reason string if the data is stale, else None."""
    if data_date is None:
        return None
    if data_date > as_of:
        return f"data date {data_date} is after the as-of date {as_of}"
    max_age = cfg.calendar.max_input_age_days
    if max_age is not None and (as_of - data_date).days > max_age:
        return f"data date {data_date} is more than {max_age} days before {as_of}"
    return None


def _skip(trigger: str, prior, active: bool, reason: str, **values) -> RuleOutcome:
    return RuleOutcome(TriggerResult(trigger, SKIPPED, active, False, f"{trigger} skipped: {reason}", values), prior)


def _monthly_gate(trigger: str, prior, active: bool, as_of: dt.date, cfg: Config) -> Optional[RuleOutcome]:
    if cfg.calendar.monthly_triggers_require_month_end and not is_month_end(as_of):
        return RuleOutcome(TriggerResult(trigger, NOT_SCHEDULED, active, False,
                                         f"{trigger} not checked: {as_of} is not a month-end", {}), prior)
    return None


# ---- T1: market correction -------------------------------------------------
def t1_sgov_level(stage: str, cfg: Config) -> float:
    if stage == T1_DEFENSIVE:
        return cfg.t1.sgov_defensive
    if stage == T1_ESCALATED:
        return cfg.t1.sgov_escalation
    return 0.0


def evaluate_t1(market: Optional[MarketInputs], prior: T1State, cfg: Config, as_of: dt.date) -> RuleOutcome:
    c, tol = cfg.t1, cfg.float_tolerance
    gate = _monthly_gate("T1", prior, prior.active, as_of, cfg)
    if gate:
        return gate
    if market is None or market.t1_sp500_close is None or market.t1_sma10 is None or (
            market.t1_sp500_dd is None and market.sp500_52w_high is None):
        return _skip("T1", prior, prior.active, "S&P 500 close, drawdown/52-week high or 10-month MA missing")
    st = _stale(market.asof_date, as_of, cfg)
    if st:
        return _skip("T1", prior, prior.active, st)
    close, ma = float(market.t1_sp500_close), float(market.t1_sma10)
    high = float(market.sp500_52w_high) if market.sp500_52w_high is not None else None
    if ma <= 0 or close <= 0 or (high is not None and high <= 0):
        return _skip("T1", prior, prior.active, "non-positive S&P 500 input")

    # t1_sp500_dd is a POSITIVE drawdown (0.10 = 10% below the 52-week high)
    dd = float(market.t1_sp500_dd) if market.t1_sp500_dd is not None else max(0.0, 1.0 - close / high)
    if dd < 0:
        return _skip("T1", prior, prior.active, f"t1_sp500_dd {dd} is negative; expected a positive drawdown")
    cmp = _ge if c.drawdown_inclusive else _gt
    hit_def = cmp(dd, c.drawdown_defensive, tol)
    hit_esc = cmp(dd, c.drawdown_escalation, tol)
    above_ma = (close > ma) if c.redeploy_strictly_above else (close >= ma)

    stage = prior.stage
    if stage == T1_NORMAL:
        stage = T1_ESCALATED if hit_esc else T1_DEFENSIVE if hit_def else T1_NORMAL
    elif stage == T1_DEFENSIVE and hit_esc:
        stage = T1_ESCALATED
    elif stage == T1_ESCALATED and c.allow_deescalation and not hit_esc and hit_def:
        stage = T1_DEFENSIVE
    entered_now = prior.stage == T1_NORMAL and stage != T1_NORMAL

    values = {"t1_sp500_close": close, "sp500_52w_high": high, "t1_sma10": ma, "t1_sp500_dd": round(dd, 6),
              "above_sma10": above_ma, "asof_date": market.asof_date.isoformat() if market.asof_date else None,
              "stage_before": prior.stage}
    high_txt = f" {high:,.2f}" if high is not None else ""
    desc = (f"S&P 500 month-end close {close:,.2f} is {_pct(dd)} below its 52-week high{high_txt}; "
            f"10-month MA {ma:,.2f} ({'close above' if above_ma else 'close not above'} MA)")

    # Redeploy check
    if stage != T1_NORMAL and above_ma and (not entered_now or c.allow_same_month_redeploy):
        new = T1State()
        values.update(stage_after=T1_NORMAL, sgov_level=None)
        if entered_now:
            reason = (f"T1 not fired: {desc}. The drawdown reached the "
                      f"{_pct(c.drawdown_defensive, 0)} threshold, but the close is also above the "
                      f"10-month MA, so the redeploy condition holds in the same month.")
            return RuleOutcome(TriggerResult("T1", NOT_FIRED, False, False, reason, values), new)
        reason = (f"T1 redeploy: {desc}. First month-end close above the 10-month MA since the "
                  f"defensive stage began on {prior.entered}; SGOV returns to its target weight and "
                  f"equities are bought back at target weights.")
        return RuleOutcome(TriggerResult("T1", RELEASED, False, True, reason, values), new)

    level = t1_sgov_level(stage, cfg)
    values.update(stage_after=stage, sgov_level=level if stage != T1_NORMAL else None)
    if stage == prior.stage:
        if stage == T1_NORMAL:
            reason = f"T1 not fired: {desc}; below the {_pct(c.drawdown_defensive, 0)} threshold."
            return RuleOutcome(TriggerResult("T1", NOT_FIRED, False, False, reason, values), prior)
        reason = (f"T1 active ({stage}, SGOV {_pct(level, 0)} since {prior.since}): {desc}; "
                  f"waiting for a month-end close above the 10-month MA.")
        return RuleOutcome(TriggerResult("T1", ACTIVE, True, False, reason, values), prior)

    iso = as_of.isoformat()
    new = T1State(stage=stage, since=iso, entered=prior.entered if prior.active else iso)
    if stage == T1_ESCALATED and prior.stage != T1_ESCALATED:
        reason = (f"T1 escalation: {desc}; drawdown is at or beyond {_pct(c.drawdown_escalation, 0)}, "
                  f"so SGOV rises to {_pct(level, 0)} of Section B, funded pro-rata from SPMO, QUAL and the growth sleeve.")
    elif stage == T1_DEFENSIVE and prior.stage == T1_NORMAL:
        reason = (f"T1 defensive: {desc}; drawdown is at or beyond {_pct(c.drawdown_defensive, 0)}, "
                  f"so SGOV rises to {_pct(level, 0)} of Section B, funded pro-rata from SPMO, QUAL and the growth sleeve.")
    else:
        reason = (f"T1 step-down: {desc}; drawdown is back under {_pct(c.drawdown_escalation, 0)}, "
                  f"so SGOV returns to the {_pct(level, 0)} defensive level.")
    return RuleOutcome(TriggerResult("T1", FIRED, True, True, reason, values), new)


# ---- T2: momentum underperformance -----------------------------------------
def evaluate_t2(momentum: Optional[MomentumInputs], prior: T2State, cfg: Config, as_of: dt.date) -> RuleOutcome:
    c, tol = cfg.t2, cfg.float_tolerance
    gate = _monthly_gate("T2", prior, prior.active, as_of, cfg)
    if gate:
        return gate

    # A running hold is time-based and does not need return data.
    if prior.active:
        elapsed = months_between(prior.start_month, as_of)
        if elapsed >= c.hold_months:
            reason = (f"T2 hold over: the {c.hold_months}-month SPMO-to-QUAL shift that began "
                      f"{prior.start_month} ended {prior.end_month}; SPMO and QUAL return to target.")
            return RuleOutcome(TriggerResult("T2", RELEASED, False, True, reason,
                                             {"months_elapsed": elapsed, "start_month": prior.start_month,
                                              "end_month": prior.end_month}), T2State())
        reason = (f"T2 active: SPMO-to-QUAL shift of {c.shift_points * 100:.0f} points in month "
                  f"{elapsed + 1} of {c.hold_months} (began {prior.start_month}, ends {prior.end_month}).")
        return RuleOutcome(TriggerResult("T2", ACTIVE, True, False, reason,
                                         {"months_elapsed": elapsed, "start_month": prior.start_month,
                                          "end_month": prior.end_month}), prior)

    k = c.consecutive_months
    if momentum is None or len(momentum.spmo_returns) < k or len(momentum.sp500_returns) < k:
        return _skip("T2", prior, False, f"fewer than {k} months of SPMO and S&P 500 returns")
    spmo = [momentum.spmo_returns[i] for i in range(len(momentum.spmo_returns) - k, len(momentum.spmo_returns))]
    spx = [momentum.sp500_returns[i] for i in range(len(momentum.sp500_returns) - k, len(momentum.sp500_returns))]
    if any(v is None or (isinstance(v, float) and math.isnan(v)) for v in spmo + spx):
        return _skip("T2", prior, False, "a monthly return in the window is missing")
    if momentum.months:
        if len(momentum.months) != len(momentum.spmo_returns) or momentum.months[-1] != month_label(as_of):
            return _skip("T2", prior, False,
                         f"latest return month {momentum.months[-1]} does not match as-of month {month_label(as_of)}")

    diffs = [a - b for a, b in zip(spmo, spx)]
    if c.shortfall_aggregation == "sum":
        total = sum(diffs)
    else:
        pa = pb = 1.0
        for a, b in zip(spmo, spx):
            pa *= 1 + a
            pb *= 1 + b
        total = pa - pb
    trailed_all = all(d < 0 for d in diffs)
    shortfall = -total
    hit = (_ge if c.shortfall_inclusive else _gt)(shortfall, c.min_total_shortfall, tol)
    values = {"monthly_differences": [round(d, 8) for d in diffs], "total_difference": round(total, 8),
              "months_trailing": sum(d < 0 for d in diffs), "window_months": k}
    diff_txt = ", ".join(_pct(d, 2) for d in diffs)
    if trailed_all and hit:
        start = month_label(as_of)
        end = add_months(start, c.hold_months)
        values.update(start_month=start, end_month=end)
        reason = (f"T2 fired: SPMO trailed the S&P 500 in {k} consecutive months ({diff_txt}), "
                  f"total {_pct(total, 2)}, meeting the {_pct(c.min_total_shortfall, 1)} shortfall threshold; "
                  f"shift {c.shift_points * 100:.0f} points from SPMO to QUAL for {c.hold_months} months (ends {end}).")
        return RuleOutcome(TriggerResult("T2", FIRED, True, True, reason, values),
                           T2State(active=True, start_month=start, end_month=end))
    why = (f"SPMO trailed in {values['months_trailing']} of the last {k} months" if not trailed_all
           else f"total shortfall {_pct(shortfall, 2)} is below {_pct(c.min_total_shortfall, 1)}")
    reason = f"T2 not fired: monthly SPMO minus S&P 500 differences {diff_txt}; {why}."
    return RuleOutcome(TriggerResult("T2", NOT_FIRED, False, False, reason, values), prior)


# ---- T3: fundamental deterioration -----------------------------------------
def t3_tests(f: FundamentalsInput, cfg: Config) -> Dict[str, Optional[bool]]:
    """Return {"eps": bool|None, "roe": ..., "debt_ebitda": ...}; None = not evaluable."""
    c, tol = cfg.t3, cfg.float_tolerance
    eps = None
    if f.eps_latest is not None and f.eps_year_ago is not None and f.eps_year_ago > 0:
        eps = _lt(f.eps_latest / f.eps_year_ago - 1.0, -c.eps_decline, tol)
    roe = None
    if f.roe_latest is not None and f.roe_year_ago is not None:
        roe = _lt(f.roe_latest - f.roe_year_ago, -c.roe_decline_points, tol)
    lev = None
    if f.debt_ebitda_latest is not None and f.debt_ebitda_year_ago is not None:
        lev = _gt(f.debt_ebitda_latest - f.debt_ebitda_year_ago, c.debt_ebitda_rise, tol)
    return {"eps": eps, "roe": roe, "debt_ebitda": lev}


def _t3_changes(f: FundamentalsInput) -> dict:
    out = {}
    if f.eps_latest is not None and f.eps_year_ago not in (None, 0) and f.eps_year_ago > 0:
        out["eps_change"] = round(f.eps_latest / f.eps_year_ago - 1.0, 6)
    if f.roe_latest is not None and f.roe_year_ago is not None:
        out["roe_change_points"] = round((f.roe_latest - f.roe_year_ago) * 100, 4)
    if f.debt_ebitda_latest is not None and f.debt_ebitda_year_ago is not None:
        out["debt_ebitda_change"] = round(f.debt_ebitda_latest - f.debt_ebitda_year_ago, 6)
    return out


def _t3_name_info(f: FundamentalsInput, cfg: Config) -> dict:
    tests = t3_tests(f, cfg)
    not_eval = []
    for k, v in tests.items():
        if v is None:
            if k == "eps" and f.eps_year_ago is not None and f.eps_year_ago <= 0:
                why = "prior EPS is zero or negative, so the percent change is undefined"
            elif k == "debt_ebitda":
                why = "debt or EBITDA line missing (or EBITDA <= 0)"
            else:
                why = "figure missing"
            not_eval.append({"test": k, "why": why})
    return {"basis": f.basis, "period_end": f.period_end.isoformat() if f.period_end else None,
            "tests": tests, "failed": sum(v is True for v in tests.values()),
            "evaluable": sum(v is not None for v in tests.values()), "not_evaluable": not_eval,
            **_t3_changes(f)}


def evaluate_t3(fundamentals: Optional[Mapping[str, FundamentalsInput]], reviews: Mapping[str, bool],
                prior: T3State, cfg: Config, as_of: dt.date,
                quarterly: Optional[Mapping[str, FundamentalsInput]] = None) -> RuleOutcome:
    """T3 on ANNUAL fiscal-year figures (latest FY vs prior FY).

    Interpretation decisions (coordinator, 2026-11-29):
    - only annual figures can fire; quarterly YoY figures are logged as an early warning;
    - negative/zero prior EPS => EPS test not evaluable; missing debt line => Debt/EBITDA not evaluable;
    - a name fires only with >= min_failed_tests failures among the tests that CAN be evaluated;
    - every not-evaluable test is logged with its cause.
    """
    c = cfg.t3
    sleeve = set(cfg.portfolio.sleeve_names)
    cuts = dict(prior.cuts)
    per_name: Dict[str, dict] = {}
    notes, not_evaluable_log, early = [], [], {}
    newly_fired, released = [], []

    for name, f in sorted((fundamentals or {}).items()):
        if name not in sleeve:
            notes.append(f"{name} ignored (not a growth-sleeve name)")
            continue
        if f.basis != "annual":
            notes.append(f"{name} {f.basis} figures passed as annual input; treated as early warning only")
            quarterly = {**(quarterly or {}), name: f}
            continue
        info = _t3_name_info(f, cfg)
        not_evaluable_log += [f"{name} {x['test']}: {x['why']}" for x in info["not_evaluable"]]
        fails = tuple(k for k, v in info["tests"].items() if v is True)
        if len(fails) >= c.min_failed_tests:
            frac = c.cut_fraction_all_three_fail if len(fails) == 3 else c.cut_fraction
            old = cuts.get(name)
            same = old is not None and tuple(old.failed_tests) == fails
            cuts[name] = T3Cut(fired_on=old.fired_on if same else as_of.isoformat(), failed_tests=fails,
                               review=old.review if same else "pending", cut_fraction=frac)
            if not same:
                newly_fired.append(name)
            info["outcome"] = "fired"
        else:
            if name in cuts:
                del cuts[name]
                released.append(name)
            info["outcome"] = "not_fired"
        per_name[name] = info

    for name, f in sorted((quarterly or {}).items()):
        if name not in sleeve:
            continue
        q = _t3_name_info(f, cfg)
        q["meets_threshold"] = q["failed"] >= c.min_failed_tests
        early[name] = q

    for name, ok in sorted(reviews.items()):
        if name in cuts:
            cuts[name] = replace(cuts[name], review="confirmed" if ok else "rejected")
        else:
            notes.append(f"review for {name} ignored (no open T3 signal)")

    new_state = T3State(cuts=cuts)
    before = prior.active_cuts(c.require_human_confirmation)
    after = new_state.active_cuts(c.require_human_confirmation)
    state_changed = ({n: x.cut_fraction for n, x in before.items()} != {n: x.cut_fraction for n, x in after.items()})
    pending = sorted(n for n, x in cuts.items() if x.review == "pending")
    warn = sorted(n for n, q in early.items() if q["meets_threshold"])
    values = {"names": per_name, "active_cuts": sorted(after), "pending_review": pending,
              "rejected": sorted(n for n, x in cuts.items() if x.review == "rejected"),
              "not_evaluable": not_evaluable_log, "early_warning_quarterly": early,
              "early_warning_names": warn, "notes": notes}

    def describe(n):
        x = cuts[n]
        return f"{n} failed {len(x.failed_tests)} of 3 ({', '.join(x.failed_tests)})"

    parts = []
    if newly_fired:
        parts.append("newly flagged on annual figures: " + "; ".join(describe(n) for n in newly_fired))
    if after:
        parts.append(f"halving (proceeds to {c.destination}): " + ", ".join(sorted(after)))
    if pending:
        parts.append("awaiting a person's confirmation that no one-time item caused the failure: " + ", ".join(pending))
    if released:
        parts.append(f"restored (fewer than {c.min_failed_tests} evaluable tests fail): " + ", ".join(released))
    if not_evaluable_log:
        parts.append("not evaluable: " + "; ".join(not_evaluable_log))
    if warn:
        parts.append("quarterly YoY early warning (does not fire): " + ", ".join(warn))

    if not per_name and not reviews:
        status = ACTIVE if after else (PENDING_REVIEW if pending else NOT_SCHEDULED)
    elif pending and not after:
        status = PENDING_REVIEW
    elif after and state_changed:
        status = FIRED
    elif after:
        status = ACTIVE
    elif released:
        status = RELEASED
    else:
        status = NOT_FIRED
    if status == NOT_SCHEDULED:
        reason = "T3 not checked: no new annual fundamentals this run."
        if warn:
            reason += " Quarterly YoY early warning (does not fire): " + ", ".join(warn) + "."
    else:
        if not parts or (status == NOT_FIRED and not newly_fired):
            parts.insert(0, f"no growth-sleeve name fails {c.min_failed_tests} of its evaluable tests")
        reason = f"T3 {status.replace('_', ' ')}: " + "; ".join(parts) + "."
    return RuleOutcome(TriggerResult("T3", status, bool(after), state_changed, reason, values), new_state)


# ---- T4: tech valuation ----------------------------------------------------
def evaluate_t4(tech: Optional[TechValuationInputs], prior: T4State, cfg: Config, as_of: dt.date) -> RuleOutcome:
    c, tol = cfg.t4, cfg.float_tolerance
    gate = _monthly_gate("T4", prior, prior.active, as_of, cfg)
    if gate:
        return gate
    if tech is None or tech.t4_relpb_z is None:
        return _skip("T4", prior, prior.active, "tech relative price-to-book z-score (t4_relpb_z) missing")
    st = _stale(tech.asof_date, as_of, cfg)
    if st:
        return _skip("T4", prior, prior.active, st)
    z = float(tech.t4_relpb_z)
    values: Dict[str, Any] = {"t4_relpb_z": z,
                              "asof_date": tech.asof_date.isoformat() if tech.asof_date else None}

    if prior.active:
        if _lt(z, c.z_restore, tol):
            reason = (f"T4 restore: tech relative P/B z-score {z:.2f} is below {c.z_restore}; "
                      f"the growth sleeve returns to its target weight.")
            return RuleOutcome(TriggerResult("T4", RELEASED, False, True, reason, values), T4State())
        reason = (f"T4 active since {prior.since}: z-score {z:.2f} is not below {c.z_restore}; "
                  f"growth sleeve stays trimmed.")
        return RuleOutcome(TriggerResult("T4", ACTIVE, True, False, reason, values), prior)

    # 12-month change of the relative multiple, in LOGS (DATA_FORMATS.md t4_relpb_d12).
    if tech.t4_relpb_d12 is not None:
        d12 = float(tech.t4_relpb_d12)
    elif tech.rel_pb is not None and tech.rel_pb_12m_ago is not None and tech.rel_pb > 0 and tech.rel_pb_12m_ago > 0:
        d12 = math.log(tech.rel_pb / tech.rel_pb_12m_ago)
    else:
        return _skip("T4", prior, False, "12-month change of the relative multiple (t4_relpb_d12) missing", **values)
    thresh = math.log(1.0 + c.rel_multiple_rise_12m)     # "more than 25%" <=> log change > ln(1.25)
    values.update(t4_relpb_d12=round(d12, 6), rise_12m_pct=round(math.exp(d12) - 1.0, 6),
                  d12_threshold_log=round(thresh, 6), rel_pb=tech.rel_pb, rel_pb_12m_ago=tech.rel_pb_12m_ago)
    z_hit = _gt(z, c.z_entry, tol)
    r_hit = _gt(d12, thresh, tol)
    desc = (f"z-score {z:.2f} (needs > {c.z_entry}), 12-month change {_pct(math.exp(d12) - 1.0)} "
            f"(log {d12:.4f}; needs > {_pct(c.rel_multiple_rise_12m, 0)}, log {thresh:.4f})")
    if z_hit and r_hit:
        reason = (f"T4 fired: tech relative price-to-book {desc}; trim the growth sleeve by "
                  f"{_pct(c.trim_fraction, 0)} pro-rata across both slices into {c.destination}.")
        return RuleOutcome(TriggerResult("T4", FIRED, True, True, reason, values),
                           T4State(active=True, since=as_of.isoformat()))
    reason = f"T4 not fired: tech relative price-to-book {desc}."
    return RuleOutcome(TriggerResult("T4", NOT_FIRED, False, False, reason, values), prior)


# ---- T5: Section A funding (read only) -------------------------------------
def t5_growth_path(year: int, cfg: Config) -> float:
    c = cfg.t5
    return c.growth_path_base_value * (1.0 + c.growth_path_rate) ** (year - c.growth_path_base_year)


def evaluate_t5(holdings: Optional[HoldingsInputs], cfg: Config, as_of: dt.date) -> RuleOutcome:
    """Stateless. Returns a watch flag (2029-2032) or a transfer amount (January 2033).

    Section A is read only: only its total value is used, and nothing in this
    rule produces a trade inside Section A.
    """
    c, tol = cfg.t5, cfg.float_tolerance
    year = as_of.year
    if as_of.month != c.check_month or (year not in c.watch_years and year != c.action_year):
        return RuleOutcome(TriggerResult("T5", NOT_SCHEDULED, False, False,
                                         "T5 not checked: runs each January from "
                                         f"{min(c.watch_years)} to {c.action_year}.", {}), None)
    if holdings is None or holdings.section_a_total is None:
        return _skip("T5", None, False, "Section A total value missing")
    st = _stale(holdings.asof_date, as_of, cfg)
    if st:
        return _skip("T5", None, False, st)
    A = float(holdings.section_a_total)
    if year in c.watch_years:
        L = t5_growth_path(year, cfg)
        fr = A / L
        proj = A * (1.0 + c.projection_rate) ** (c.action_year - year)
        low = _lt(fr, c.watch_funded_ratio, tol)
        short = _lt(proj, c.reserve, tol)
        values = {"year": year, "section_a_value": A, "growth_path_value": round(L, 2),
                  "funded_ratio": round(fr, 6), "projection_2033": round(proj, 2),
                  "reserve": c.reserve, "projected_gap": round(max(0.0, c.reserve - proj), 2)}
        desc = (f"Section A ${A:,.0f} is {_pct(fr)} of its {_pct(c.growth_path_rate, 0)} growth path "
                f"(${L:,.0f}); {_pct(c.projection_rate, 0)} projection to {c.action_year} is ${proj:,.0f} "
                f"vs the ${c.reserve:,.0f} reserve")
        if low and short:
            return RuleOutcome(TriggerResult("T5", WATCH, False, False,
                                             f"T5 watch: {desc}. No early earmark; projected gap "
                                             f"${values['projected_gap']:,.0f}.", values), None)
        return RuleOutcome(TriggerResult("T5", NOT_FIRED, False, False, f"T5 not flagged: {desc}.", values), None)

    # action year (January only)
    if not holdings.section_b:
        return _skip("T5", None, False, "Section B holdings missing")
    B = holdings.section_b_total
    shortfall = c.reserve - A
    values = {"year": year, "section_a_value": A, "section_b_value": B, "reserve": c.reserve,
              "shortfall": round(max(0.0, shortfall), 2)}
    if shortfall > tol:
        transfer = min(shortfall, B)
        values["transfer"] = round(transfer, 2)
        reason = (f"T5 transfer: Section A ${A:,.0f} is ${shortfall:,.0f} short of the ${c.reserve:,.0f} reserve; "
                  f"transfer min(shortfall, Section B ${B:,.0f}) = ${transfer:,.0f} from Section B to Section A, "
                  f"SGOV first. The two books stay separate.")
        return RuleOutcome(TriggerResult("T5", FIRED, True, True, reason, values), None)
    values["transfer"] = 0.0
    return RuleOutcome(TriggerResult("T5", NOT_FIRED, False, False,
                                     f"T5 not fired: Section A ${A:,.0f} meets the ${c.reserve:,.0f} reserve; no transfer.",
                                     values), None)


# ---- T6: glide path ---------------------------------------------------------
def glide_progress(as_of: dt.date, cfg: Config):
    """Return (started, step, steps) for the calendar quarter containing as_of.

    Step conventions (config t6.step_convention; same names and meaning as
    optimize/targets.py glide_step, so Phase 2 and Phase 3 report the same step):
      "ten_step" (default): 2030Q4 -> 1/10, ..., 2033Q1 (January 2033) -> 10/10
      "nine_step_ends_q4_2032": 2030Q4 -> 1/9, ..., 2032Q4 -> 9/9
      "backtest": 2030Q4 -> 0/9, 2031Q1 -> 1/9, ..., 2033Q1 -> 9/9
    The glide weights themselves are built by Phase 3, not here.
    """
    conv = cfg.t6.step_convention
    total = cfg.t6.total_steps
    elapsed = _quarter_index(as_of) - _quarter_index(cfg.t6.start)
    if elapsed < 0:
        return False, 0, total
    if conv != "backtest":
        elapsed += 1
    return True, min(total, elapsed), total


def evaluate_t6(cfg: Config, as_of: dt.date) -> RuleOutcome:
    started, step, steps = glide_progress(as_of, cfg)
    e = cfg.t6.end_weights
    end_txt = f"{e['SPMO']*100:.0f}/{e['QUAL']*100:.0f}/{e['GROWTH']*100:.0f}/{e['SGOV']*100:.0f}"
    values = {"step": step, "steps": steps, "step_label": f"{step} of {steps}", "fraction": round(step / steps, 6),
              "convention": cfg.t6.step_convention, "start": cfg.t6.start.isoformat(),
              "end": cfg.t6.end.isoformat(), "end_mix": dict(e)}
    if not started:
        return RuleOutcome(TriggerResult("T6", NOT_SCHEDULED, False, False,
                                         f"T6 not started: glide path begins {cfg.t6.start.isoformat()}.",
                                         values), None)
    new_step = is_quarter_end(as_of, cfg)
    values["quarter_end_run"] = new_step
    reason = (f"T6: glide step {step} of {steps} toward {end_txt} (SPMO/QUAL/growth/SGOV), "
              f"{step / steps:.1%} of the way from the Section 2 targets.")
    return RuleOutcome(TriggerResult("T6", FIRED if new_step else ACTIVE, True, new_step, reason, values), None)
