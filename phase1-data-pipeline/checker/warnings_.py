"""Structured warnings (schema in DATA_FORMATS.md)."""
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Warning_:
    code: str
    severity: str
    dataset: str
    message: str
    ticker: Optional[str] = None
    triggers: list = field(default_factory=list)
    last_date: Optional[str] = None
    detail: dict = field(default_factory=dict)

    def to_dict(self):
        d = asdict(self)
        return {k: d[k] for k in ["code", "severity", "dataset", "ticker", "triggers",
                                  "message", "last_date", "detail"]}
