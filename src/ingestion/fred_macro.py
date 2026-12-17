"""FRED public CSV macroeconomic data ingestion module."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import pandas as pd
import requests

from src.config import MacroSeriesConfig, RAW_FRED_DIR


FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"


class FredMacroClient:
    """Downloads public macroeconomic time series CSVs from FRED without API keys."""

    def __init__(self, raw_dir: Path = RAW_FRED_DIR) -> None:
        self.raw_dir = raw_dir
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": "FinanceOS-Research contact@financeos.local"}
        )

    def fetch_series(
        self, series: MacroSeriesConfig, force_refresh: bool = False
    ) -> dict[str, Any]:
        """Fetch a single FRED series CSV and store an immutable raw copy."""
        url = FRED_CSV_URL.format(series_id=series.series_id)
        dest = self.raw_dir / f"{series.series_id}.csv"
        retrieved_at = datetime.now(timezone.utc).isoformat()

        if dest.exists() and not force_refresh:
            df = pd.read_csv(dest)
            return {
                "series_id": series.series_id,
                "dataset": "fred_macro",
                "status": "cached",
                "source_url": url,
                "retrieved_at": retrieved_at,
                "file_path": str(dest),
                "record_count": int(len(df)),
                "error": None,
            }

        try:
            resp = self.session.get(url, timeout=30)
            resp.raise_for_status()
            text = resp.text
            if "DATE" not in text[:100].upper() and "observation_date" not in text[:100]:
                raise ValueError(f"Unexpected FRED CSV header for {series.series_id}")
            dest.write_text(text, encoding="utf-8")
            df = pd.read_csv(dest)
            return {
                "series_id": series.series_id,
                "dataset": "fred_macro",
                "status": "downloaded",
                "source_url": url,
                "retrieved_at": retrieved_at,
                "file_path": str(dest),
                "record_count": int(len(df)),
                "error": None,
            }
        except Exception as exc:
            return {
                "series_id": series.series_id,
                "dataset": "fred_macro",
                "status": "error",
                "source_url": url,
                "retrieved_at": retrieved_at,
                "file_path": str(dest),
                "record_count": 0,
                "error": str(exc),
            }
