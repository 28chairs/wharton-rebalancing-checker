"""Phase 2 must not emit target weights or anything weight-like (Phase 3 owns weights)."""
import datetime as dt
import json
import re
from pathlib import Path

from trigger_engine import (CheckerInputs, FundamentalsInput, HoldingsInputs, MarketInputs, MomentumInputs,
                            TechValuationInputs, evaluate)

BANNED_KEYS = re.compile(r"weight|sgov_level|end_mix|cut_fraction\"\s*:\s*[0-9]|trim|shift_points|group_weights",
                         re.I)


def _keys(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            out.append(k)
            _keys(v, out)
    elif isinstance(o, list):
        for v in o:
            _keys(v, out)
    return out


def test_output_has_no_weight_like_fields(cfg):
    s = None
    for as_of, kw in [
        (dt.date(2030, 12, 31), dict(market=MarketInputs(80.0, 100.0, 95.0),
                                     momentum=MomentumInputs([0.0] * 3, [0.01] * 3),
                                     tech=TechValuationInputs(2.4, t4_relpb_d12=0.3),
                                     fundamentals={"NWSA": FundamentalsInput(0.5, 1.0, 0.1, 0.2, 2.0, 1.0, filing_date=dt.date(2030, 11, 30))})),
        (dt.date(2031, 1, 31), dict(t3_reviews={"NWSA": True},
                                    holdings=HoldingsInputs({"SGOV": 1.0}, 300000.0))),
        (dt.date(2033, 1, 31), dict(holdings=HoldingsInputs({"SGOV": 50000.0, "QUAL": 150000.0}, 400000.0))),
    ]:
        r = evaluate(CheckerInputs(as_of=as_of, **kw), s, cfg)
        s = r.state
        d = r.to_dict()
        keys = _keys(d, [])
        assert not [k for k in keys if re.search(r"weight|sgov_level|end_mix|group_weights|trim|shift", k, re.I)]
        assert not any(c.get("cut_fraction") for c in d["state"]["t3"]["cuts"].values())
        text = json.dumps(d)
        assert "target_weights" not in text and "% of Section B" not in text


def test_no_weight_code_in_package():
    root = Path(__file__).resolve().parent.parent / "trigger_engine"
    for f in root.glob("*.py"):
        if f.name == "config.py":
            continue   # config loader mirrors thresholds.toml (shared with Phase 3)
        code = f.read_text()
        for bad in ("end_weights", "sgov_defensive", "sgov_escalation", "trim_fraction", "shift_points",
                    "cut_fraction_all_three_fail", "glide_group_weights", "target_weights ="):
            assert bad not in code, (f.name, bad)
