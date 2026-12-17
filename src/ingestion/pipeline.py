"""Unified ingestion orchestrator for SEC EDGAR, FRED macro, and market data."""

from __future__ import annotations

from typing import Any

from src.config import ensure_directories, get_companies, get_macro_series
from src.ingestion.fred_macro import FredMacroClient
from src.ingestion.market_data import MarketDataClient
from src.ingestion.sec_edgar import SECEdgarClient


def run_ingestion(force_refresh: bool = False) -> list[dict[str, Any]]:
    """Run all public data ingestion steps and return audit log entries."""
    ensure_directories()
    companies = get_companies()
    macro_series = get_macro_series()

    sec_client = SECEdgarClient()
    fred_client = FredMacroClient()
    market_client = MarketDataClient()

    logs: list[dict[str, Any]] = []

    for company in companies:
        sec_logs = sec_client.fetch_all_for_company(company, force_refresh=force_refresh)
        logs.extend(sec_logs)
        mkt_log = market_client.fetch_company_market_data(company, force_refresh=force_refresh)
        logs.append(mkt_log)

    for series in macro_series:
        fred_log = fred_client.fetch_series(series, force_refresh=force_refresh)
        logs.append(fred_log)

    return logs
