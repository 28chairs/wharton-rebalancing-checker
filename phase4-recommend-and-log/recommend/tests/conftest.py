import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parents[2]
if str(CHECKER) not in sys.path:
    sys.path.insert(0, str(CHECKER))

FIXTURES = Path(__file__).parent / "fixtures"
ALL_FIXTURES = sorted(p.stem for p in FIXTURES.glob("*.json"))


@pytest.fixture
def load():
    from recommend.contract import load_run_input
    return lambda name: load_run_input(FIXTURES / f"{name}.json")


@pytest.fixture
def raw():
    import json
    return lambda name: json.loads((FIXTURES / f"{name}.json").read_text())


@pytest.fixture
def log(tmp_path):
    from recommend.decision_log import DecisionLog
    return DecisionLog(tmp_path / "decision_log.jsonl")
