"""Phase 4 of the Section B rebalancing checker: recommendations and decision log.

Turns trigger results (Phase 2) and target weights (Phase 3) into a trade list,
plain-English reasons, a "not fired" summary, a readable report, and an
append-only decision log with a human approval gate.

The checker only recommends. Nothing is marked executed without a recorded
human sign-off (see ``decision_log.DecisionLog.mark_executed``).
"""

from .contract import (  # noqa: F401
    Adjustment,
    ContractError,
    Holdings,
    Position,
    RunInput,
    TargetWeights,
    TriggerResult,
    load_run_input,
)
from .trades import Trade, TradePlan, build_trade_plan  # noqa: F401
from .decision_log import ApprovalError, DecisionLog, LogIntegrityError  # noqa: F401

__all__ = [
    "Adjustment", "ContractError", "Holdings", "Position", "RunInput",
    "TargetWeights", "TriggerResult", "load_run_input",
    "Trade", "TradePlan", "build_trade_plan",
    "ApprovalError", "DecisionLog", "LogIntegrityError",
]
