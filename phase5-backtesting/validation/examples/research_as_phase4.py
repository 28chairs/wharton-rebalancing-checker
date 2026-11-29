"""Reference implementation of PHASE4_CONTRACT.md backed by the research engine.

Purpose: prove the contract + replay path reproduces the research numbers, and give
Jimmy (Phase 4) a working example of the exact shapes the harness expects.
  python3 run_validation.py --impl examples/research_as_phase4.py
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from harness.research_env import load
from harness.adapters import research_cfg
from harness.replay import glide_fn, ASSETS
from harness.inputs import Inputs

_inp = None
def _inputs():
    global _inp
    if _inp is None: _inp = Inputs()
    return _inp

def generate_targets(policy, start, end, variant="spliced", glide=None):
    """Month-end decisions of the checker, run from a fresh state at `start` (inclusive) to `end` (inclusive).
    Returns DataFrame indexed by 'YYYY-MM' with MOM, QUAL, GRO, CASH (sum to 1), rebalance (bool), state (str)."""
    _, engine, _ = load(); inp = _inputs()
    data = inp.variant(variant)
    # Trigger states do not depend on portfolio weights, so the no-glide run gives the state path;
    # a rebalance happens at quarter-ends or when that state changes (research engine rule).
    base = engine.run(data, inp.sig, research_cfg(policy), start, end, return_path=True)["w"]
    state = base.round(6).astype(str).agg("|".join, axis=1)
    cfg = research_cfg(policy)
    if glide: cfg["glide"] = glide_fn(glide["end"], glide["start_month"], glide.get("end_month", 60))
    w = engine.run(data, inp.sig, cfg, start, end, return_path=True)["w"] if glide else base
    q = np.array([p.month in (3, 6, 9, 12) for p in w.index])
    chg = (state != state.shift()).to_numpy().copy(); chg[0] = False
    out = w[ASSETS].copy(); out["rebalance"] = q | chg; out["state"] = state.values
    out.index = out.index.astype(str)
    return out

def glide_weights(m):
    """Section B T6 target in month m of 2028-01..2032-12 (m=33 is Oct 2030 = Q4 2030 start; m=60 is Jan 2033)."""
    return glide_fn([0.10, 0.50, 0.05, 0.35], 33, 60)(m)

def t5_transfer(A, B, R):
    """Jan 2033: min(shortfall, Section B value)."""
    return min(max(0.0, R - A), B)
