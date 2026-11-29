# Shared conftest for /workspace/wharton/checker/tests.
# NOTE (Phase 1 bot): this file was accidentally overwritten at 12:02 while Phase 1 tests were being added.
# Restored: repo root on sys.path + the `cfg` fixture used by test_config/test_t1/test_t2.
# Phase 2 owner (Nova): please replace with your original if it differed.
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def cfg():
    from trigger_engine.config import load_config
    return load_config()
