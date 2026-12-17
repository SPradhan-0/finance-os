"""Market price, volume, and share metadata ingestion via yfinance."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import pandas as pd
import yfinance as yf

from src.config import CompanyConfig, RAW_MARKET_DIR, get_project_settings


class MarketDataClient:
    """Fetches historical equity prices, dividends, and company metadata via yfinance."""

    def __init__(self, raw_dir: Path = RAW_MARKET_DIR) -> None:
        self.raw_dir = raw_dir
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        settings = get_project_settings()
        self.start_date = settings.get("start_date", "2013-01-01")

    def fetch_company_market_data(
        self, company: CompanyConfig, force_refresh: bool = False
    ) -> dict[str, Any]:
        """Download daily OHLCV history and ticker info JSON for a company."""
        prices_path = self.raw_dir / f"{company.ticker}_prices.csv"
        info_path = self.raw_dir / f"{company.ticker}_info.json"
        retrieved_at = datetime.now(timezone.utc).isoformat()
        source_url = f"yfinance://ticker/{company.ticker}?start={self.start_date}"

        if prices_path.exists() and info_path.exists() and not force_refresh:
            df = pd.read_csv(prices_path)
            return {
                "ticker": company.ticker,
                "dataset": "yfinance_market",
                "status": "cached",
                "source_url": source_url,
                "retrieved_at": retrieved_at,
                "file_path": str(prices_path),
                "record_count": int(len(df)),
                "error": None,
            }

        try:
            ticker_obj = yf.Ticker(company.ticker)
            hist = ticker_obj.history(
                start=self.start_date,
                auto_adjust=False,
                actions=True,
            )
            if hist.empty:
                raise ValueError(f"Empty yfinance history returned for {company.ticker}")

            hist = hist.reset_index()
            hist["Date"] = pd.to_datetime(hist["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
            hist["ticker"] = company.ticker
            hist.to_csv(prices_path, index=False)

            try:
                info = ticker_obj.info or {}
            except Exception:
                info = {}
            safe_info = {
                k: v
                for k, v in info.items()
                if isinstance(v, (str, int, float, bool, type(None)))
            }
            safe_info["ticker"] = company.ticker
            safe_info["retrieved_at"] = retrieved_at
            with open(info_path, "w", encoding="utf-8") as fh:
                json.dump(safe_info, fh, indent=2)

            return {
                "ticker": company.ticker,
                "dataset": "yfinance_market",
                "status": "downloaded",
                "source_url": source_url,
                "retrieved_at": retrieved_at,
                "file_path": str(prices_path),
                "record_count": int(len(hist)),
                "error": None,
            }
        except Exception as exc:
            return {
                "ticker": company.ticker,
                "dataset": "yfinance_market",
                "status": "error",
                "source_url": source_url,
                "retrieved_at": retrieved_at,
                "file_path": str(prices_path),
                "record_count": 0,
                "error": str(exc),
            }
