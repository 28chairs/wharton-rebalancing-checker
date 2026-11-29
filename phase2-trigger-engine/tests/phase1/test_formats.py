"""Snapshot files match schema.py and DATA_FORMATS.md (run after the pipeline)."""
import json
import re
import pandas as pd
import pytest
from checker import config, schema

LATEST = config.SNAPSHOTS / "latest"
DOC = (config.ROOT / "DATA_FORMATS.md").read_text()
pytestmark = pytest.mark.skipif(not (LATEST / "manifest.json").exists(), reason="run the pipeline first")


@pytest.mark.parametrize("fname,cols", sorted(schema.SNAPSHOT_FILES.items()))
def test_columns(fname, cols):
    df = pd.read_csv(LATEST / fname, nrows=5)
    assert list(df.columns) == cols
    assert f"`{fname}`" in DOC
    for c in cols:
        assert c in DOC, f"{fname}:{c} not documented"


def test_holdings_input_documented():
    for c in schema.HOLDINGS_INPUT:
        assert c in DOC


def test_warnings_schema():
    ws = json.loads((LATEST / "warnings.json").read_text())
    for w in ws:
        assert list(w) == schema.WARNING_FIELDS
        assert w["code"] in schema.WARNING_CODES and w["severity"] in schema.SEVERITIES
        assert isinstance(w["triggers"], list) and isinstance(w["detail"], dict)
    for code in schema.WARNING_CODES:
        assert code in DOC, code


def test_manifest_and_dtypes():
    m = json.loads((LATEST / "manifest.json").read_text())
    assert set(m["trigger_data_ready"]) == {"baseline", "T1", "T2", "T3", "T4", "T5", "T6"}
    for f in m["files"]:
        assert (LATEST / f).exists()
    p = pd.read_csv(LATEST / "prices_daily.csv")
    assert set(p.ticker) == set(config.PRICE_TICKERS)
    assert pd.to_datetime(p.date, format="%Y-%m-%d").notna().all()
    assert not p.duplicated(["date", "ticker"]).any()
    mo = pd.read_csv(LATEST / "monthly.csv")
    assert mo.month.str.fullmatch(r"\d{4}-\d{2}").all()
    assert (mo.dist_52w_high.dropna() <= 1e-9).all()
    tp = pd.read_csv(LATEST / "tech_pb.csv")
    assert tp.is_proxy.all() and set(tp.source) <= {"french", "nowcast_xlk_spy"}


def test_t3_status_values_and_official_basis():
    t = pd.read_csv(LATEST / "t3_inputs.csv", keep_default_na=False)
    assert set(t.basis) <= {schema.T3_BASIS_OFFICIAL, schema.T3_BASIS_EARLY}
    assert (t.official.astype(str) == (t.basis == schema.T3_BASIS_OFFICIAL).astype(str)).all()
    for k in ("eps", "roe", "debt_ebitda"):
        assert set(t[k + "_status"]) <= schema.T3_STATUS
        assert set(t[k + "_reason"]) <= schema.T3_REASONS
        ne = t[k + "_status"] == "not_evaluable"
        assert (t.loc[ne, k + "_reason"] != "").all() and (t.loc[~ne, k + "_reason"] == "").all()
    for v in schema.T3_STATUS | (schema.T3_REASONS - {""}):
        assert v in DOC, v


def test_manifest_holdings_source():
    m = json.loads((LATEST / "manifest.json").read_text())
    assert m["holdings_source"] in {"model", "user_file"}
    assert m["t3_official_basis"] == "annual"
    if m["holdings_source"] == "model":
        h = pd.read_csv(LATEST / "holdings.csv", keep_default_na=False)
        assert h.note.str.startswith("MODEL").all()


def test_filing_dates_present_and_labelled():
    t = pd.read_csv(LATEST / "t3_inputs.csv", keep_default_na=False)
    for pre in ("", "prior_"):
        has = t[pre + "filing_date"] != ""
        assert set(t[pre + "filing_date_source"]) <= schema.FILING_DATE_SOURCES
        assert (t.loc[has, pre + "filing_date_source"] != "").all() and (t.loc[~has, pre + "filing_date_source"] == "").all()
        pe = t[("prior_" if pre else "") + "period_end"]
        assert (t.loc[has, pre + "filing_date"] > pe[has]).all()          # filed after the period it reports
        assert (t.loc[has, pre + "filing_date"] != pe[has]).all()          # never the period end
    for v in ("filing_date_source", "sec_edgar_first_after_period", "yfinance_earnings_date", "FILING_DATE_MISSING"):
        assert v in DOC
