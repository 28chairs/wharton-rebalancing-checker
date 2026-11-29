"""Adapters: the one seam between the harness and a checker implementation.

Every adapter answers the same question: "run checker policy P from a fresh state over
[start, end] (or `months` months) on data variant V, optionally with a T6 glide spec;
give me month-end target weights / returns".

  ResearchAdapter      - the research engine (research_snapshot/engine.py). Source of truth.
  TargetsModuleAdapter - a Python module implementing the Phase 4 contract
                         (see ../PHASE4_CONTRACT.md); its targets are replayed by harness.replay.
"""
import importlib.util, os
import numpy as np, pandas as pd
from .research_env import load
from .replay import replay, glide_fn, ASSETS, BASE

POLICIES = ["baseline", "original", "optimized", "t1_original", "t1_optimized",
            "t2_original", "t2_optimized", "t4_original", "t4_optimized"]

def research_cfg(policy):
    _, engine, configs = load()
    if policy == "baseline": return engine.default_cfg()
    if policy == "original": return configs.orig()
    if policy == "optimized": return configs.opt()
    trig, kind = policy.split("_")
    return (configs.orig if kind == "original" else configs.opt)(trig)

class NotProvided(Exception):
    pass

class CheckerAdapter:
    name = "abstract"
    def run(self, inputs, policy, start, end=None, variant="spliced", months=None, glide=None):
        """-> dict(rets, vals, weights[DataFrame ASSETS], turnover, events)"""
        raise NotImplementedError
    def glide_weights(self, m):          # T5 MC: Section B weights in month m (0..59) of 2028-01..2032-12
        raise NotProvided
    def t5_transfer(self, A, B, R):      # T5 MC: Jan 2033 transfer amount
        raise NotProvided

class ResearchAdapter(CheckerAdapter):
    name = "research"
    def run(self, inputs, policy, start, end=None, variant="spliced", months=None, glide=None):
        _, engine, _ = load()
        cfg = research_cfg(policy)
        if glide: cfg["glide"] = glide_fn(glide["end"], glide["start_month"], glide.get("end_month", 60))
        r = engine.run(inputs.variant(variant), inputs.sig, cfg, start, end, months=months, return_path=True)
        r["weights"] = r.pop("w")
        return r
    def glide_weights(self, m):
        return glide_fn([0.10, 0.50, 0.05, 0.35], 33, 60)(m)   # == mc_t5.bw
    def t5_transfer(self, A, B, R):
        return min(max(0.0, R - A), B)                          # == mc_t5 T = min(H, B)

class TargetsModuleAdapter(CheckerAdapter):
    """Wraps a module exposing generate_targets(...) per PHASE4_CONTRACT.md."""
    def __init__(self, path):
        spec = importlib.util.spec_from_file_location("phase4_impl", path)
        self.mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.mod)
        self.name = "module:" + os.path.basename(path)
        self.path = path
    def monthly_returns(self):
        return self.mod.monthly_returns() if hasattr(self.mod, "monthly_returns") else None
    def run(self, inputs, policy, start, end=None, variant="spliced", months=None, glide=None):
        rets = inputs.variant(variant)
        idx = rets.loc[start:end].index
        if months is not None: idx = idx[:months]
        t = self.mod.generate_targets(policy=policy, start=str(idx[0]), end=str(idx[-1]), variant=variant, glide=glide)
        t = t.copy(); t.index = pd.PeriodIndex(t.index, freq="M")
        missing = idx.difference(t.index)
        if len(missing): raise ValueError(f"generate_targets missing {len(missing)} months, e.g. {missing[0]}")
        t = t.loc[idx]
        w = t[ASSETS].values
        if (w < -1e-9).any() or (np.abs(w.sum(1) - 1) > 1e-6).any():
            raise ValueError("weights must be >= 0 and sum to 1 (PRD Section 8 / Phase 3 weight checks)")
        return replay(rets, t)
    def glide_weights(self, m):
        if not hasattr(self.mod, "glide_weights"): raise NotProvided
        return np.asarray(self.mod.glide_weights(m), float)
    def t5_transfer(self, A, B, R):
        if not hasattr(self.mod, "t5_transfer"): raise NotProvided
        return float(self.mod.t5_transfer(A, B, R))
