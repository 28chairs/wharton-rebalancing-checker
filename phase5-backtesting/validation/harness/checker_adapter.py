"""Adapter for the built checker in /workspace/wharton/checker (Phases 1-3 decisions; Phase 4 is
the trade-list / log layer on top and does not change target weights).

Historical replay, month by month, fresh state at the window start:
  Phase 1  store/signals_monthly.csv  -> MarketInputs (T1) and TechValuationInputs (T4)
  T2 input -> MomentumInputs from the research spliced MOM / MKT series (SPMO and SPY from
              2015-11 / 1993-03, French proxies before; Phase 1 only carries real-ETF months)
  Phase 2  trigger_engine.engine.evaluate(...)          -> EngineState
  Phase 3  optimize.states_from_engine + build_targets   -> name-level weights -> 4 sleeves
  rebalance = calendar quarter-end OR a T1/T2/T4 status of fired/released (state change)
The harness then replays those targets on the research return series (harness.replay).

Profiles
  shipped        : config/thresholds.toml + optimize DEFAULTS exactly as checked in
  research_match : same code, with the exposed options forced to the research conventions
                   (T2 strict '<' shortfall, equity_adjustment_mode=backtest, glide_mode=research_monthly,
                   t6_research_eval=data_month). Since Nov 29 12:30 these are mostly the shipped defaults.
T6 in 5-year windows: month k of the window is given to Phase 3 as the data date 2028-01+k (month-end),
and Phase 3's own date rule (glide_fraction) decides the fraction. Full-history runs pass t6_fraction=0.
"""
import calendar, datetime as dt, hashlib, importlib, os, sys, tomllib, copy
import numpy as np, pandas as pd
from .adapters import CheckerAdapter, NotProvided
from .replay import replay, ASSETS

CHECKER = os.environ.get("CHECKER_DIR", "/workspace/wharton/checker")
SLEEVE_TO_ASSET = {"SPMO": "MOM", "QUAL": "QUAL", "GROWTH": "GRO", "SGOV": "CASH"}
POLICY_TRIGGERS = {"baseline": set(), "optimized": {"T1", "T2", "T4"}, "t1_optimized": {"T1"},
                   "t2_optimized": {"T2"}, "t4_optimized": {"T4"}}

def _num(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) or pd.isna(v) else float(v)

class CheckerPipelineAdapter(CheckerAdapter):
    def __init__(self, profile="shipped", checker_dir=CHECKER):
        self.profile = profile; self.dir = checker_dir; self.name = f"checker_{profile}"
        if checker_dir not in sys.path: sys.path.insert(0, checker_dir)
        sys.dont_write_bytecode = True
        self.te_engine = importlib.import_module("trigger_engine.engine")
        self.te_inputs = importlib.import_module("trigger_engine.inputs")
        self.te_config = importlib.import_module("trigger_engine.config")
        self.te_rules = importlib.import_module("trigger_engine.rules")
        self.opt = importlib.import_module("optimize")
        raw = tomllib.load(open(os.path.join(checker_dir, "config", "thresholds.toml"), "rb"))
        ocfg = {}
        if profile == "research_match":
            raw = copy.deepcopy(raw); raw["t2"]["shortfall_inclusive"] = False
            raw.setdefault("resolver", {})["equity_adjustment_mode"] = "backtest"
            ocfg = {"equity_adjustment_mode": "backtest", "glide_mode": "research_monthly", "t6_research_eval": "data_month"}
        elif profile != "shipped":
            raise ValueError(profile)
        self.cfg = self.te_config.config_from_dict(raw, source_path="thresholds.toml (" + profile + ")")
        self.ocfg_over = ocfg
        self.ocfg = self.opt.get_cfg(dict(ocfg))
        s = pd.read_csv(os.path.join(checker_dir, "store", "signals_monthly.csv"))
        s.index = pd.PeriodIndex(s["month"], freq="M"); self.sig = s
        self.code_hash = self._hash()

    def _hash(self):
        h = hashlib.sha256()
        for sub in ("trigger_engine", "optimize", "config", "checker", "recommend"):
            for root, _, files in sorted(os.walk(os.path.join(self.dir, sub))):
                if "__pycache__" in root or "/tests" in root: continue
                for f in sorted(files):
                    if f.endswith((".py", ".toml")): h.update(open(os.path.join(root, f), "rb").read())
        h.update(open(os.path.join(self.dir, "store", "signals_monthly.csv"), "rb").read())
        return h.hexdigest()[:12]

    def supports(self, policy):
        return policy in POLICY_TRIGGERS

    # ---- one month of Phase 1 -> Phase 2 inputs
    def _inputs(self, p, inp):
        I = self.te_inputs
        as_of = dt.date(p.year, p.month, calendar.monthrange(p.year, p.month)[1])
        r = self.sig.loc[p] if p in self.sig.index else None
        market = tech = None
        if r is not None:
            dd = dt.date.fromisoformat(r["asof_date"]) if isinstance(r["asof_date"], str) else None
            c, hi, ma = _num(r["t1_sp500_close"]), _num(r["sp500_52w_high"]), _num(r["t1_sma10"])
            if None not in (c, hi, ma): market = I.MarketInputs(c, hi, ma, dd)
            z = _num(r["t4_relpb_z"])
            if z is not None: tech = I.TechValuationInputs(z, _num(r["rel_pb"]), _num(r["rel_pb_12m_ago"]), dd)
        df = inp.research_df; i = df.index.get_loc(p)
        # research convention: T2 streak counters start at 0 at the start of each run (engine.run), so only
        # months inside the run feed the 3-month window; before 3 in-run months T2 gets no momentum input.
        i0 = df.index.get_loc(self._run_start) if getattr(self, "_run_start", None) is not None else 0
        win = df.iloc[max(i0, i - 2):i + 1]
        mom = I.MomentumInputs(list(win["MOM"]), list(win["MKT"]), [str(x) for x in win.index]) if len(win) == 3 else None
        return as_of, I.CheckerInputs(as_of=as_of, market=market, momentum=mom, tech=tech)

    def _glide_cfg(self, glide):
        if not glide: return None
        o = dict(self.ocfg_over)
        sm = glide["start_month"]; y, m = 2028 + sm // 12, sm % 12 + 1
        o["t6_start"] = (y, (m - 1) // 3 + 1)
        e = glide["end"]; o["t6_end_mix"] = {"SPMO": e[0], "QUAL": e[1], "GROWTH": e[2], "SGOV": e[3]}
        return self.opt.get_cfg(o)

    def run(self, inp, policy, start, end=None, variant="spliced", months=None, glide=None, glide_source=None):
        """glide_source: 'fraction' (default) passes t6_fraction = optimize.research_fraction(k) for window month k,
        which is the research rule (a evaluated every month, applied at the window's real quarter-ends).
        'dates' instead gives Phase 3 a fake data date 2028-01+k and lets its own calendar rule
        (latest quarter-end <= data month) decide; that matches research only when the window starts in
        Jan/Apr/Jul/Oct, because live T6 is calendar-anchored while research windows start in any month."""
        if not self.supports(policy): raise NotProvided(policy)
        glide_source = glide_source or os.environ.get("CHECKER_GLIDE_SOURCE", "fraction")
        trig = POLICY_TRIGGERS[policy]
        rets = inp.variant(variant)
        idx = rets.loc[start:end].index
        if months is not None: idx = idx[:months]
        gcfg = self._glide_cfg(glide) or self.ocfg
        R = self.te_rules
        state = None; rows = []
        self._run_start = idx[0] if len(idx) else None
        for k, p in enumerate(idx):
            as_of, ci = self._inputs(p, inp)
            if trig:
                res = self.te_engine.evaluate(ci, state, self.cfg); state = res.state
                st = res.state.to_dict()
                t1_stage = st["t1"]["stage"] if "T1" in trig else "normal"
                t2_on = bool(st["t2"]["active"]) and "T2" in trig
                t4_on = bool(st["t4"]["active"]) and "T4" in trig
                changed = any(t in trig for t in res.changed)
            else:
                t1_stage, t2_on, t4_on, changed = "normal", False, False, False
            if glide and glide_source == "fraction":
                ts = self.opt.TriggerStates(asof_date=as_of, t1_tier=self.opt.adapters.T1_STAGE_TO_TIER[t1_stage],
                                            t2_active=t2_on, t4_active=t4_on,
                                            t6_fraction=float(self.opt.research_fraction(k, gcfg)))
            elif glide:
                fy, fm = 2028 + k // 12, k % 12 + 1
                fake = dt.date(fy, fm, calendar.monthrange(fy, fm)[1])
                ts = self.opt.TriggerStates(asof_date=fake, t1_tier=self.opt.adapters.T1_STAGE_TO_TIER[t1_stage],
                                            t2_active=t2_on, t4_active=t4_on)
            else:
                ts = self.opt.TriggerStates(asof_date=as_of, t1_tier=self.opt.adapters.T1_STAGE_TO_TIER[t1_stage],
                                            t2_active=t2_on, t4_active=t4_on, t6_fraction=0.0)
            w = self.opt.build_targets(ts, gcfg).sleeves
            row = {SLEEVE_TO_ASSET[s]: float(v) for s, v in w.items()}
            # research convention: the first month of a fresh run has no prior state, so it only rebalances on a
            # quarter-end (engine.run: prev_state None). A live checker would trade at once; this keeps runs comparable.
            row["rebalance"] = (p.month in (3, 6, 9, 12)) or (changed and k > 0)
            row["state"] = f"{t1_stage}|{int(t2_on)}|{int(t4_on)}"
            rows.append(row)
        t = pd.DataFrame(rows, index=idx)
        tot = t[ASSETS].sum(axis=1)
        if (np.abs(tot - 1) > 1e-6).any(): raise ValueError("checker weights do not sum to 1")
        return replay(rets, t)

    def glide_weights(self, m):
        """T5 MC path: Section B rebalanced monthly to the glide (mc_t5.bw), using Phase 3's research_fraction(m)."""
        w = self.opt.sleeves_of(self.opt.glide_weights_at(self.opt.research_fraction(m, self.ocfg), self.ocfg))
        return np.array([w["SPMO"], w["QUAL"], w["GROWTH"], w["SGOV"]])

    def t5_transfer(self, A, B, R):
        if B <= 0: return 0.0
        cfg = self.opt.get_cfg(dict(self.ocfg_over, t5_reserve=R))
        hold = {"SPMO": 0.10 * B, "QUAL": 0.50 * B, "SGOV": 0.35 * B, "MSFT": 0.05 * B}
        plan = self.opt.plan_transfer(dt.date(2033, 1, 3), A, hold, {"SPMO": .10, "QUAL": .50, "SGOV": .35, "MSFT": .05}, cfg)
        return float(plan["transfer"])
