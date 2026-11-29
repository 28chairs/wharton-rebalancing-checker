"""Column lists for every snapshot file (source of truth for DATA_FORMATS.md)."""
PRICES_DAILY = ["date", "ticker", "close", "adj_close", "volume", "source"]
MONTHLY = ["month", "ticker", "asof_date", "month_complete", "close", "adj_close", "ret_m",
           "high_52w", "dist_52w_high", "sma10", "above_sma10"]
FUNDAMENTALS = ["ticker", "freq", "period_end", "diluted_eps", "net_income", "ebitda",
                "total_debt", "stockholders_equity", "currency", "fetched_at"]
T3_INPUTS = ["ticker", "basis", "period_end", "prior_period_end", "eps", "eps_prior", "eps_change",
             "roe", "roe_prior", "roe_change_pts", "debt_ebitda", "debt_ebitda_prior",
             "debt_ebitda_change", "complete"]
TECH_PB = ["month", "rel_pb_log", "rel_pb", "z_10y", "chg_12m_log", "chg_12m", "source", "is_proxy"]
HOLDINGS_INPUT = ["as_of", "section", "ticker", "shares", "market_value_usd"]
HOLDINGS = ["as_of", "section", "ticker", "shares", "price", "price_date", "market_value_usd",
            "value_source", "weight_in_section"]
WARNING_FIELDS = ["code", "severity", "dataset", "ticker", "triggers", "message", "last_date", "detail"]
WARNING_CODES = {"FETCH_FAILED", "FALLBACK_SOURCE", "MISSING_TICKER", "STALE", "GAP", "NAN",
                 "INSUFFICIENT_HISTORY", "FUNDAMENTALS_MISSING", "PROXY", "HOLDINGS_MISMATCH",
                 "HOLDINGS_PRICE_STALE", "HOLDINGS_INVALID"}
SEVERITIES = {"error", "warn", "info"}
SNAPSHOT_FILES = {
    "prices_daily.csv": PRICES_DAILY, "monthly.csv": MONTHLY, "fundamentals.csv": FUNDAMENTALS,
    "t3_inputs.csv": T3_INPUTS, "tech_pb.csv": TECH_PB, "holdings.csv": HOLDINGS,
}
