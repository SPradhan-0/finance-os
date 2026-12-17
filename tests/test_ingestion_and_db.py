"""Tests for configuration, raw ingestion artifacts, standardization, and SQLite DB integrity."""

from __future__ import annotations

import pandas as pd

from src.config import DB_PATH, RAW_FRED_DIR, RAW_MARKET_DIR, RAW_SEC_DIR, get_companies, get_macro_series
from src.storage.db import list_tables, read_table


def test_config_universe_has_six_companies_and_eight_macro() -> None:
    companies = get_companies()
    tickers = {c.ticker for c in companies}
    assert tickers == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    macro = get_macro_series()
    assert len(macro) == 8


def test_raw_files_present_and_nonempty() -> None:
    for comp in get_companies():
        assert (RAW_SEC_DIR / f"{comp.ticker}_companyfacts.json").stat().st_size > 100_000
        assert (RAW_SEC_DIR / f"{comp.ticker}_submissions.json").stat().st_size > 10_000
        assert (RAW_MARKET_DIR / f"{comp.ticker}_prices.csv").stat().st_size > 10_000
    for s in get_macro_series():
        assert (RAW_FRED_DIR / f"{s.series_id}.csv").stat().st_size > 500


def test_sqlite_tables_and_panel_completeness() -> None:
    assert DB_PATH.exists()
    tables = set(list_tables(DB_PATH))
    expected = {
        "companies",
        "standardized_financials",
        "annual_financials",
        "macro_quarterly",
        "market_quarterly",
        "panel_dataset",
        "data_quality_audit",
        "financial_ratios",
    }
    assert expected.issubset(tables)

    std = read_table("standardized_financials", DB_PATH)
    assert std.duplicated(subset=["ticker", "calendar_quarter"]).sum() == 0
    for t in ("PG", "CL", "KMB", "ADBE", "MSFT", "CRM"):
        t_rows = std[std["ticker"] == t]
        assert len(t_rows) >= 40, f"{t} has fewer than 40 quarters"
        assert t_rows["revenue"].notna().all()
        assert t_rows["net_income"].notna().all()
        assert t_rows["total_assets"].notna().all()
        assert t_rows["operating_cash_flow"].notna().all()
