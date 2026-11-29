"""End-to-end run without network, from the store/raw cache of earlier real pulls."""
import datetime as dt
import json
import pytest
from checker import config, pipeline


@pytest.mark.skipif(not any((config.STORE / "prices").glob("yf_prices_*.csv")), reason="no cached pull yet")
def test_offline_run(tmp_path):
    d = pipeline.run(dt.date(2026, 11, 29), live=False, out_root=tmp_path)
    m = json.loads((d / "manifest.json").read_text())
    for f in m["files"]:
        assert (d / f).exists()
    ws = json.loads((d / "warnings.json").read_text())
    assert any(w["code"] == "FALLBACK_SOURCE" for w in ws)   # offline must say it used the cache
    assert (tmp_path / "latest" / "signals_monthly.csv").exists()


@pytest.mark.skipif(not any((config.STORE / "prices").glob("yf_prices_*.csv")), reason="no cached pull yet")
def test_stale_run_date_flags_errors(tmp_path):
    d = pipeline.run(dt.date(2027, 1, 15), live=False, out_root=tmp_path)
    m = json.loads((d / "manifest.json").read_text())
    assert m["trigger_data_ready"]["T1"] is False and m["trigger_data_ready"]["T2"] is False
