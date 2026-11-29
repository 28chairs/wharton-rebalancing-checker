"""Phase 4 settings. Defaults below; override with a TOML file (``--config``) and/or CLI flags.

Precedence: CLI flag > TOML file > defaults. Example ``recommend.toml`` sits next to this file.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields, replace
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "recommend.toml"


@dataclass(frozen=True)
class Phase4Config:
    fractional: bool = False            # whole shares by default
    min_trade_usd: float = 100.0        # skip trades smaller than this (0 = off)
    sweep_to: str | None = "SGOV"       # put leftover cash into this ticker in whole shares (None = off)
    glide_total_steps: int = 10         # Phase 3 default ten_step convention (optimize/README.md)
    glide_start: date = date(2030, 10, 1)  # Q4 2030 = step 1
    t5_funding: str = "proportional_overweight"  # Jan 2033 transfer funding; see t5_funding.py

    def __post_init__(self) -> None:
        from .t5_funding import check_mode
        check_mode(self.t5_funding)

    def with_overrides(self, **kw: Any) -> "Phase4Config":
        return replace(self, **{k: v for k, v in kw.items() if v is not None})


def load_config(path: str | Path | None = None) -> Phase4Config:
    """Load defaults, then the TOML file's ``[recommend]`` table if the file exists."""
    p = Path(path) if path else DEFAULT_CONFIG_PATH
    cfg = Phase4Config()
    if not p.exists():
        if path:
            raise FileNotFoundError(p)
        return cfg
    data = tomllib.loads(p.read_text()).get("recommend", {})
    known = {f.name for f in fields(Phase4Config)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"unknown [recommend] settings in {p}: {sorted(unknown)}")
    if "sweep_to" in data and data["sweep_to"] in ("", "none", "None", False):
        data["sweep_to"] = None
    if "glide_start" in data and isinstance(data["glide_start"], str):
        data["glide_start"] = date.fromisoformat(data["glide_start"])
    return replace(cfg, **data)
