"""All Phase 1 settings in one place. Nothing here is a market value."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # /workspace/wharton/checker
STORE = ROOT / "store" / "raw"                          # raw cached pulls
SNAPSHOTS = ROOT / "snapshots"
EXAMPLE_HOLDINGS = ROOT / "examples" / "holdings_example.csv"
RESEARCH_DATA = Path("/workspace/wharton/data")         # read-only research inputs (fallback only)

CORE_ETFS = ["SPMO", "QUAL", "SGOV"]
SLEEVE_AI = ["MSFT", "AVGO", "TSM", "ANET"]
SLEEVE_LAURA = ["ADBE", "NWSA", "ADSK", "SHOP", "FIG", "SCHL", "DUOL"]
SLEEVE = SLEEVE_AI + SLEEVE_LAURA
INDEX = ["^GSPC", "SPY"]
AUX = ["XLK"]  # auxiliary: only for the clearly-labelled T4 nowcast extension
SECTION_B_TICKERS = CORE_ETFS + SLEEVE
PRICE_TICKERS = SECTION_B_TICKERS + INDEX + AUX

# Which triggers depend on which ticker's prices (used to route warnings).
TICKER_TRIGGERS = {t: ["baseline"] for t in SECTION_B_TICKERS}
TICKER_TRIGGERS["SPMO"] = ["baseline", "T2"]
TICKER_TRIGGERS["^GSPC"] = ["T1"]
TICKER_TRIGGERS["SPY"] = ["T2"]
TICKER_TRIGGERS["XLK"] = ["T4"]
OPTIONAL_TICKERS = set(AUX)  # missing/stale -> warn, not error

# Derived-series parameters (match backtest/data.py)
HIGH_52W_DAYS = 252
HIGH_52W_MIN_DAYS = 200
SMA_MONTHS = 10
Z_WINDOW_MONTHS = 120
Z_MIN_MONTHS = 60

# Data-check thresholds
STALE_PRICE_BDAYS = 2
GAP_CALENDAR_DAYS = 5
GAP_LOOKBACK_YEARS = 2
NAN_LOOKBACK_ROWS = 252
STALE_FUNDAMENTALS_DAYS = 200
STALE_TECHPB_MONTHS = 2

FRENCH_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FRENCH_FILES = {
    "industry12": "12_Industry_Portfolios_CSV.zip",
    "factors": "F-F_Research_Data_Factors_CSV.zip",
}
FRENCH_LOCAL_FALLBACK = {
    "industry12": RESEARCH_DATA / "12_Industry_Portfolios.zip",
    "factors": RESEARCH_DATA / "F-F_Research_Data_Factors.zip",
}
