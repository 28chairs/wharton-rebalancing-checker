"""Filing-date matching (offline). The fixture is hand-made test data, not real SEC filings."""
import json
from pathlib import Path
import pandas as pd
import pytest
from checker import config, sec
from checker.fundamentals import t3_inputs
from checker.schema import FUNDAMENTALS, T3_INPUTS

FIX = Path(__file__).parent / "fixtures" / "sec_submissions_fixture.json"


@pytest.fixture
def fixture_store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORE", tmp_path)
    d = tmp_path / "sec"; d.mkdir()
    (d / "CIK0000000001.json").write_text(FIX.read_text())
    (d / "company_tickers.json").write_text(json.dumps({"0": {"cik_str": 1, "ticker": "FIXT", "title": "FIXTURE CO"}}))
    return d


def subs(fixture_store):
    df, how = sec.submissions(1, live=False)
    assert how == "cache"
    return df


def test_match_rules(fixture_store):
    s = subs(fixture_store)
    m = sec.match_filing(s, "2025-12-31", "A")
    assert (m["date"], m["form"], m["source"]) == ("2026-02-18", "10-K", "sec_edgar")    # original, not 10-K/A
    m = sec.match_filing(s, "2024-12-31", "A")                       # reportDate 2024-12-28: within ±5 days
    assert (m["date"], m["source"]) == ("2025-02-20", "sec_edgar")
    m = sec.match_filing(s, "2026-09-30", "Q")
    assert (m["date"], m["form"]) == ("2026-11-04", "10-Q")
    m = sec.match_filing(s, "2025-12-31", "Q")                        # Q4 -> the 10-K
    assert (m["form"], m["date"]) == ("10-K", "2026-02-18") and "Q4" in m["note"]
    m = sec.match_filing(s, "2026-06-30", "Q")                        # foreign filer: largest 6-K, not the revenue one
    assert (m["form"], m["date"]) == ("6-K", "2026-08-13") and "fs.htm" in m["note"]


def test_first_after_period_and_blank(fixture_store):
    s = subs(fixture_store)
    m = sec.match_filing(s, "2025-10-15", "A")                        # no reportDate match -> first 10-K after
    assert m["source"] == "sec_edgar_first_after_period" and m["date"] == "2026-02-18"
    m = sec.match_filing(s, "2020-12-31", "A")
    assert m["date"] is None                                           # never invent / never use the period end
    assert sec.match_filing(pd.DataFrame(columns=sec.COLS), "2025-12-31", "A")["date"] is None


def _t3():
    r = lambda pe, eps: dict(ticker="FIXT", freq="A", period_end=pe, diluted_eps=eps, net_income=10, ebitda=20,
                             total_debt=5, stockholders_equity=100, currency="USD", fetched_at="x")
    return t3_inputs(pd.DataFrame([r("2025-12-31", 2.0), r("2024-12-31", 1.0)], columns=FUNDAMENTALS))


def test_attach_offline(fixture_store):
    t3, ws, meta = sec.attach_filing_dates(_t3(), live=False, earnings_fallback=None)
    r = t3.iloc[0]
    assert (r.filing_date, r.filing_form, r.filing_date_source) == ("2026-02-18", "10-K", "sec_edgar")
    assert (r.prior_filing_date, r.prior_filing_form) == ("2025-02-20", "10-K")
    assert list(t3[T3_INPUTS].columns) == T3_INPUTS
    assert any(w.code == "FALLBACK_SOURCE" for w in ws)               # offline = cache, and it says so


def test_unknown_ticker_uses_earnings_fallback_then_blank(fixture_store):
    t = _t3(); t["ticker"] = "NOPE"
    t3, ws, _ = sec.attach_filing_dates(t, live=False, earnings_fallback=lambda tk, pe: "2026-02-05" if pe == "2025-12-31" else None)
    r = t3.iloc[0]
    assert (r.filing_date, r.filing_date_source, r.filing_form) == ("2026-02-05", "yfinance_earnings_date", "earnings_release")
    assert r.prior_filing_date is None and r.prior_filing_date_source is None
    codes = {w.code for w in ws}
    assert {"FILING_DATE_FALLBACK", "FILING_DATE_MISSING"} <= codes


@pytest.mark.skipif(not (config.STORE / "sec" / "CIK0001046179.json").exists(), reason="no cached TSM submissions")
def test_real_cached_tsm_20f():
    s, _ = sec.submissions(1046179, live=False)
    m = sec.match_filing(s, "2025-12-31", "A")
    assert m["form"] == "20-F" and m["source"] == "sec_edgar" and m["date"] > "2025-12-31"


def test_ipo_prospectus_fallback():
    """Fiscal year before the IPO: no 10-K ever covered it -> earliest S-1 after the period end (fixture data)."""
    s = pd.DataFrame({"form": ["10-K", "424B4", "S-1/A", "S-1", "DRS"],
                      "filingDate": pd.to_datetime(["2026-02-18", "2025-07-31", "2025-07-21", "2025-07-01", "2025-04-15"]),
                      "reportDate": pd.to_datetime(["2025-12-31", None, None, None, None]),
                      "accessionNumber": list("abcde"), "primaryDocument": list("abcde"), "size": [1] * 5})
    m = sec.match_filing(s, "2024-12-31", "A")
    assert (m["date"], m["form"], m["source"]) == ("2025-07-01", "S-1", "sec_edgar_ipo_prospectus")
    assert "2025-07-31" in m["note"]                                   # mentions the final 424B4
    assert sec.match_filing(s, "2025-12-31", "A")["source"] == "sec_edgar"   # normal 10-K still wins
    assert sec.match_filing(s, "2022-12-31", "A")["date"] is None        # S-1 > 456 days later: never stretch
    s2 = s.copy(); s2.loc[0, ["filingDate", "reportDate"]] = [pd.Timestamp("2025-03-01"), pd.Timestamp("2024-12-30")]
    assert sec.match_filing(s2, "2024-12-31", "A")["form"] == "10-K"     # a matching 10-K beats the prospectus


@pytest.mark.skipif(not (config.STORE / "sec" / "CIK0001579878.json").exists(), reason="no cached FIG submissions")
def test_real_cached_fig_fy2024():
    s, _ = sec.submissions(1579878, live=False)
    m = sec.match_filing(s, "2024-12-31", "A")
    assert m["source"] == "sec_edgar_ipo_prospectus" and m["form"] == "S-1" and m["date"] > "2024-12-31"
