# Phase 1 (data pipeline) tests: make /workspace/wharton/checker and this folder importable.
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
sys.path.insert(0, str(HERE))
