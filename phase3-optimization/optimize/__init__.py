"""Phase 3 optimization module: trigger states -> Section B target weights.

See README.md. Public API:
    build_targets(TriggerStates, cfg=None) -> TargetResult
    check_weights(weights, cfg=None) -> {"ok", "violations"}
    mv_tilt(...)                         (T2 log only)
    project_reserve(A, year), plan_transfer(run_date, A, B_holdings, B_targets, asof_date=)   (T5)
    glide_fraction(asof, run), glide_weights_at(a), glide_step(run_date) label                                     (T6)
    states_from_engine(EngineResult|EngineState, asof_date), to_phase4_targets(TargetResult)    (P2/P4 adapters)
"""
from .adapters import phase4_run_fields, states_from_engine, to_phase4_targets
from .dates import implied_trade_date, resolve_trade_date
from .checks import check_weights
from .config import DEFAULTS, SHARED_CONFIG_PATH, get_cfg, shared_overrides
from .mean_variance import mv_tilt
from .schema import MVInputs, T3Name, TargetResult, TriggerStates
from .targets import (GLIDE_MODES, build_targets, glide_fraction, glide_mode, glide_step, glide_step_for_asof,
                      glide_total_steps, glide_weights, glide_weights_at, research_fraction, sleeves_of)
from .transfer import is_transfer_date, path_value, plan_transfer, project_reserve, reserve_required

__all__ = [n for n in dir() if not n.startswith("_")]
