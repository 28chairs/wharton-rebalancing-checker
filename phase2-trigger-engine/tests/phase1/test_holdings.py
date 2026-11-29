import datetime as dt
import numpy as np
import pandas as pd
import pytest
from checker import config
from checker.holdings import HoldingsError, read_holdings, value_holdings
from helpers import synth_prices

HDR = "as_of,section,ticker,shares,market_value_usd\n"


def test_model_holdings_from_closes(tmp_path):
    """Model portfolio: floor(target/close) shares, leftover to CASH, Section A = deposit at cost."""
    from checker.holdings import build_model_holdings
    p = pd.concat([synth_prices(t, "2026-11-01", "2026-11-27", lambda i, t=t: 37.0 + len(t))
                   for t in config.SECTION_B_TARGETS])
    f = tmp_path / "m.csv"
    df, info = build_model_holdings(p, f)
    assert f.read_text().startswith("# MODEL PORTFOLIO")
    h = read_holdings(f)                               # the generated file passes validation
    b = h[h.section == "B"].set_index("ticker")
    px = 37.0 + len("SPMO")
    assert b.at["SPMO", "shares"] == np.floor(150000 * 0.35 / px)
    assert np.isclose(b.market_value_usd.sum(), 150000)  # shares + CASH = deposit
    assert 0 <= b.at["CASH", "market_value_usd"] < sum(37.0 + len(t) for t in config.SECTION_B_TARGETS)
    assert h[h.section == "A"].market_value_usd.iloc[0] == 300000
    assert h.note.str.startswith("MODEL").all()
    assert np.isclose(sum(config.SECTION_B_TARGETS.values()), 1.0)


def test_model_holdings_missing_price_raises(tmp_path):
    from checker.holdings import build_model_holdings
    with pytest.raises(HoldingsError, match="no close"):
        build_model_holdings(synth_prices("SPMO"), tmp_path / "m.csv")


@pytest.mark.parametrize("body,msg", [
    ("2028-01-03,B,AAPL,,100\n", "not a Section B ticker"),
    ("2028-01-03,B,SPMO,-1,\n", "negative"),
    ("2028-01-03,B,SPMO,,\n", "give shares or market_value_usd"),
    ("2028-01-03,B,SPMO,,1\n2028-01-03,B,SPMO,,2\n", "duplicate"),
    ("2028-01-03,B,SPMO,,1\n2028-01-04,B,QUAL,,2\n", "same on every row"),
    ("2028-01-03,A,MSFT,,1\n2028-01-03,B,SPMO,,1\n", "Section A takes only"),
    ("2028-01-03,B,CASH,5,\n", "takes market_value_usd"),
    ("2028-01-03,B,SPMO,abc,\n", "not a number"),
])
def test_invalid(tmp_path, body, msg):
    f = tmp_path / "h.csv"; f.write_text(HDR + body)
    with pytest.raises(HoldingsError, match=msg):
        read_holdings(f)


def test_bad_header(tmp_path):
    f = tmp_path / "h.csv"; f.write_text("ticker,value\nSPMO,1\n")
    with pytest.raises(HoldingsError, match="header must be"):
        read_holdings(f)


def test_shares_valued_from_close_and_mismatch(tmp_path):
    f = tmp_path / "h.csv"
    f.write_text(HDR + "2026-11-27,B,SPMO,10,\n2026-11-27,B,QUAL,10,999\n2026-11-27,A,SECTION_A_TOTAL,,300000\n")
    p = pd.concat([synth_prices("SPMO", "2026-11-01", "2026-11-27", lambda i: 50.0),
                   synth_prices("QUAL", "2026-11-01", "2026-11-27", lambda i: 20.0)])
    v, w = value_holdings(read_holdings(f), p, dt.date(2026, 11, 29))
    s = v.set_index("ticker")
    assert s.at["SPMO", "market_value_usd"] == 500 and s.at["SPMO", "value_source"] == "shares_x_close"
    assert s.at["SPMO", "price_date"] == "2026-11-27"
    assert {x.code for x in w} == {"HOLDINGS_MISMATCH"}
