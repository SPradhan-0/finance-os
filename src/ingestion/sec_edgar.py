"""SEC EDGAR Company Facts and Submissions API ingestion client."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any
import requests

from src.config import CompanyConfig, RAW_SEC_DIR, get_project_settings


SEC_COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"


class SECEdgarClient:
    """Compliant SEC EDGAR REST client with rate limiting and immutable raw archival."""

    def __init__(
        self,
        user_agent: str | None = None,
        rate_limit_seconds: float | None = None,
        raw_dir: Path = RAW_SEC_DIR,
    ) -> None:
        settings = get_project_settings()
        self.user_agent = user_agent or settings.get(
            "sec_user_agent", "FinanceOS-Research contact@financeos.local"
        )
        self.rate_limit_seconds = float(
            rate_limit_seconds
            if rate_limit_seconds is not None
            else max(0.15, float(settings.get("sec_rate_limit_seconds", 0.20)))
        )
        self.raw_dir = raw_dir
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self._last_request_ts = 0.0
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.user_agent,
                "Accept-Encoding": "gzip, deflate",
                "Accept": "application/json",
            }
        )

    def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)
        self._last_request_ts = time.monotonic()

    def _fetch_json(self, url: str, dest_path: Path, force_refresh: bool = False) -> dict[str, Any]:
        retrieved_at = datetime.now(timezone.utc).isoformat()
        if dest_path.exists() and not force_refresh:
            with open(dest_path, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            return {
                "status": "cached",
                "source_url": url,
                "retrieved_at": retrieved_at,
                "file_path": str(dest_path),
                "bytes": dest_path.stat().st_size,
                "error": None,
                "data": payload,
            }

        self._respect_rate_limit()
        try:
            resp = self.session.get(url, timeout=45)
            resp.raise_for_status()
            payload = resp.json()
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            with open(dest_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            return {
                "status": "downloaded",
                "http_status": resp.status_code,
                "source_url": url,
                "retrieved_at": retrieved_at,
                "file_path": str(dest_path),
                "bytes": dest_path.stat().st_size,
                "error": None,
                "data": payload,
            }
        except Exception as exc:
            return {
                "status": "error",
                "source_url": url,
                "retrieved_at": retrieved_at,
                "file_path": str(dest_path),
                "bytes": 0,
                "error": str(exc),
                "data": None,
            }

    def fetch_company_facts(
        self, company: CompanyConfig, force_refresh: bool = False
    ) -> dict[str, Any]:
        """Download and persist raw SEC Company Facts JSON for a company."""
        cik_padded = company.cik.zfill(10)
        url = SEC_COMPANY_FACTS_URL.format(cik=cik_padded)
        dest = self.raw_dir / f"{company.ticker}_companyfacts.json"
        return self._fetch_json(url, dest, force_refresh=force_refresh)

    def fetch_submissions(
        self, company: CompanyConfig, force_refresh: bool = False
    ) -> dict[str, Any]:
        """Download and persist raw SEC Submissions JSON for a company."""
        cik_padded = company.cik.zfill(10)
        url = SEC_SUBMISSIONS_URL.format(cik=cik_padded)
        dest = self.raw_dir / f"{company.ticker}_submissions.json"
        return self._fetch_json(url, dest, force_refresh=force_refresh)

    def fetch_all_for_company(
        self, company: CompanyConfig, force_refresh: bool = False
    ) -> list[dict[str, Any]]:
        """Retrieve both Company Facts and Submissions payloads for a company."""
        facts_res = self.fetch_company_facts(company, force_refresh=force_refresh)
        sub_res = self.fetch_submissions(company, force_refresh=force_refresh)
        return [
            {
                "ticker": company.ticker,
                "dataset": "sec_companyfacts",
                **{k: v for k, v in facts_res.items() if k != "data"},
            },
            {
                "ticker": company.ticker,
                "dataset": "sec_submissions",
                **{k: v for k, v in sub_res.items() if k != "data"},
            },
        ]
