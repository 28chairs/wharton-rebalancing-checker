"""Phase 3 optimization module: trigger states -> Section B target weights.

See README.md. Public API:
    build_targets(TriggerStates, cfg=None) -> TargetResult
    check_weights(weights, cfg=None) -> {"ok", "violations"}
    mv_tilt(...)                         (T2 log only)
    project_reserve(A, year), plan_transfer(as_of, A, B_holdings, B_targets)   (T5)
    glide_step(as_of), glide_weights(step)                                     (T6)
"""
from .checks import check_weights
from .config import DEFAULTS, get_cfg
from .mean_variance import mv_tilt
from .schema import MVInputs, T3Name, TargetResult, TriggerStates
from .targets import build_targets, glide_step, glide_weights, glide_total_steps, sleeves_of
from .transfer import is_transfer_date, path_value, plan_transfer, project_reserve, reserve_required

__all__ = [n for n in dir() if not n.startswith("_")]
