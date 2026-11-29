"""Import the research engine from the read-only snapshot (never from backtest/ directly)."""
import os, sys, hashlib, json
sys.dont_write_bytecode = True  # never drop __pycache__ next to research code
HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.abspath(os.path.join(HERE, "..", "research_snapshot"))
WHARTON = os.path.abspath(os.path.join(HERE, "..", ".."))
_mods = None

def load():
    """Returns (data, engine, configs) modules from research_snapshot/."""
    global _mods
    if _mods is None:
        if SNAP not in sys.path:
            sys.path.insert(0, SNAP)
        import data, engine, configs  # noqa: E401  (research modules; data loads /workspace/wharton/data at import)
        _mods = (data, engine, configs)
    return _mods

def drift_report():
    """Compare snapshot manifest hashes with the live research code/data/CSVs."""
    man = json.load(open(os.path.join(SNAP, "MANIFEST.json")))
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else "MISSING"
    out = []
    for f, sha in man["code"].items():
        out.append(("snapshot code", f, sha == h(os.path.join(SNAP, f))))
        out.append(("live backtest code", f, sha == h(os.path.join(WHARTON, "backtest", f))))
    for f, sha in man["data"].items():
        out.append(("data", f, sha == h(os.path.join(WHARTON, "data", f))))
    for f, sha in man.get("research_csv", {}).items():
        out.append(("research csv", f, sha == h(os.path.join(WHARTON, "backtest", f))))
    return out
