"""CLI: python -m trigger_engine --inputs run.json [--state state.json] [--write-state] [--config path]"""
import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .engine import evaluate
from .inputs import CheckerInputs
from .state import EngineState


def main(argv=None):
    ap = argparse.ArgumentParser(description="Section B trigger engine (Phase 2)")
    ap.add_argument("--inputs", required=True, help="CheckerInputs JSON file")
    ap.add_argument("--state", help="EngineState JSON file from the previous run (optional)")
    ap.add_argument("--write-state", action="store_true", help="overwrite --state with the new state")
    ap.add_argument("--config", help="thresholds TOML (default: config/thresholds.toml)")
    ap.add_argument("--out", help="write the result JSON here instead of stdout")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    inputs = CheckerInputs.from_dict(json.loads(Path(a.inputs).read_text()))
    state = None
    if a.state and Path(a.state).exists():
        state = EngineState.from_json(Path(a.state).read_text())
    res = evaluate(inputs, state, cfg)
    text = res.to_json(indent=2)
    if a.out:
        Path(a.out).write_text(text)
    else:
        sys.stdout.write(text + "\n")
    if a.write_state:
        if not a.state:
            ap.error("--write-state needs --state")
        Path(a.state).write_text(res.state.to_json(indent=2))


if __name__ == "__main__":
    main()
