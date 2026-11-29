"""Column lists for every snapshot file (source of truth for DATA_FORMATS.md)."""
PRICES_DAILY = ["date", "ticker", "close", "adj_close", "volume", "source"]
MONTHLY = ["month", "ticker", "asof_date", "month_complete", "close", "adj_close", "ret_m",
           "high_52w", "dist_52w_high", "sma10", "above_sma10"]
FUNDAMENTALS = ["ticker", "freq", "period_end", "diluted_eps", "net_income", "ebitda",
                "total_debt", "stockholders_equity", "currency", "fetched_at"]
T3_INPUTS = ["ticker", "basis", "official", "period_end", "prior_period_end",
             "eps", "eps_prior", "eps_change", "eps_status", "eps_reason",
             "roe", "roe_prior", "roe_change_pts", "roe_status", "roe_reason",
             "debt_ebitda", "debt_ebitda_prior", "debt_ebitda_change", "debt_ebitda_status", "debt_ebitda_reason",
             "n_evaluable", "filing_date", "filing_form", "filing_date_source",
             "prior_filing_date", "prior_filing_form", "prior_filing_date_source"]
FILING_DATE_SOURCES = {"sec_edgar", "sec_edgar_ipo_prospectus", "sec_edgar_first_after_period", "yfinance_earnings_date", ""}
T3_BASIS_OFFICIAL = "annual"
T3_BASIS_EARLY = "quarterly_yoy_early_warning"
T3_STATUS = {"evaluable", "not_evaluable"}
T3_REASONS = {"", "no_prior_period", "eps_missing", "prior_eps_not_positive", "net_income_missing",
              "equity_missing", "equity_not_positive", "total_debt_missing", "ebitda_missing", "ebitda_not_positive"}
TECH_PB = ["month", "rel_pb_log", "rel_pb", "z_10y", "chg_12m_log", "chg_12m", "source", "is_proxy"]
HOLDINGS_INPUT = ["as_of", "section", "ticker", "shares", "market_value_usd"]
HOLDINGS_INPUT_OPTIONAL = ["note"]
HOLDINGS = ["as_of", "section", "ticker", "shares", "price", "price_date", "market_value_usd",
            "value_source", "weight_in_section", "note"]
WARNING_FIELDS = ["code", "severity", "dataset", "ticker", "triggers", "message", "last_date", "detail"]
WARNING_CODES = {"FETCH_FAILED", "FALLBACK_SOURCE", "MISSING_TICKER", "STALE", "GAP", "NAN",
                 "INSUFFICIENT_HISTORY", "FUNDAMENTALS_MISSING", "PROXY", "HOLDINGS_MISMATCH",
                 "HOLDINGS_PRICE_STALE", "HOLDINGS_INVALID", "HOLDINGS_MODEL",
                 "FILING_DATE_MISSING", "FILING_DATE_FALLBACK"}
SEVERITIES = {"error", "warn", "info"}
SNAPSHOT_FILES = {
    "prices_daily.csv": PRICES_DAILY, "monthly.csv": MONTHLY, "fundamentals.csv": FUNDAMENTALS,
    "t3_inputs.csv": T3_INPUTS, "tech_pb.csv": TECH_PB, "holdings.csv": HOLDINGS,
}
SIGNALS_MONTHLY = ["month", "asof_date", "month_complete", "t1_sp500_close", "sp500_52w_high", "t1_sp500_dd",
                   "t1_sma10", "sp500_above_sma10", "spmo_return", "sp500_return", "t2_spmo_minus_spx_month",
                   "rel_pb", "rel_pb_12m_ago", "t4_relpb_z", "t4_relpb_d12", "t4_relpb_z_d12",
                   "t4_relpb_z_nowcast", "t4_relpb_d12_nowcast"]
SNAPSHOT_FILES["signals_monthly.csv"] = SIGNALS_MONTHLY
