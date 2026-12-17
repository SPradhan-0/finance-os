"""SEC EDGAR primary 10-K / 10-Q filing document retrieval and HTML-to-text extraction."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import time
from typing import Any, Iterable
import warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import pandas as pd
import requests

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from src.analytics.screens import sec_filing_index_url
from src.config import DB_PATH, RAW_SEC_DIR, get_project_settings
from src.storage.db import db_session, init_schema, read_table
from src.storage.standardizer import _to_calendar_quarter


RAW_SEC_FILINGS_DIR = RAW_SEC_DIR / "filings"


def build_filing_document_url(cik: str, accession: str, primary_document: str) -> str:
    """Build the direct SEC EDGAR primary filing document URL."""
    cik_int = str(int(str(cik)))
    flat = accession.replace("-", "")
    doc = primary_document.lstrip("/")
    return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{flat}/{doc}"


BLOCK_TAGS = {
    "p",
    "div",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "li",
    "tr",
    "blockquote",
    "section",
    "article",
    "header",
    "footer",
    "hr",
}


def html_to_clean_text(html_content: bytes | str) -> str:
    """Convert SEC EDGAR HTML / iXBRL filing content into clean block-preserved text."""
    if isinstance(html_content, bytes):
        text_html = html_content.decode("utf-8", errors="replace")
    else:
        text_html = html_content

    soup = BeautifulSoup(text_html, "lxml")
    for tag in soup.find_all(["script", "style", "noscript"]):
        tag.decompose()
    # Remove hidden inline XBRL header/metadata blocks that pollute top-of-file text
    for hidden in soup.find_all(
        lambda t: t.name in ("ix:header", "ix:hidden")
        or (
            t.has_attr("style")
            and "display:none" in str(t.get("style", "")).replace(" ", "").lower()
        )
    ):
        hidden.decompose()

    # Format table rows cleanly on a single line while preserving inline word continuity
    for tr in soup.find_all("tr"):
        cells = [
            re.sub(r"[\xa0\u200b\s]+", " ", c.get_text()).strip()
            for c in tr.find_all(["td", "th"], recursive=False)
        ]
        if not cells:
            cells = [
                re.sub(r"[\xa0\u200b\s]+", " ", c.get_text()).strip()
                for c in tr.find_all(["td", "th"])
            ]
        cells = [c for c in cells if c]
        if cells:
            tr.clear()
            tr.append(" | ".join(cells))
        else:
            tr.decompose()

    for br in soup.find_all("br"):
        br.replace_with("\n")

    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")

    raw_text = soup.get_text()
    lines: list[str] = []
    for line in raw_text.splitlines():
        cleaned = re.sub(r"[\xa0\u200b\t ]+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


class SECDocumentFetcher:
    """Compliant SEC EDGAR HTML filing downloader with disk caching and SQLite provenance."""

    def __init__(
        self,
        user_agent: str | None = None,
        rate_limit_seconds: float | None = None,
        filings_dir: Path = RAW_SEC_FILINGS_DIR,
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
        self.filings_dir = filings_dir
        self.filings_dir.mkdir(parents=True, exist_ok=True)
        self._last_request_ts = 0.0
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.user_agent,
                "Accept-Encoding": "gzip, deflate",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
        )

    def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)
        self._last_request_ts = time.monotonic()

    def select_target_filings(
        self,
        db_path: Path = DB_PATH,
        tickers: Iterable[str] | None = None,
        forms: tuple[str, ...] = ("10-K", "10-Q"),
        limit_10k: int | None = 2,
        limit_10q: int | None = 2,
    ) -> pd.DataFrame:
        """Select target 10-K and 10-Q filings per company from sec_filings."""
        filings = read_table("sec_filings", db_path=db_path)
        companies = read_table("companies", db_path=db_path)
        if filings.empty or companies.empty:
            return pd.DataFrame()

        merged = filings.merge(companies[["ticker", "cik", "name"]], on="ticker", how="inner")
        merged = merged[merged["form"].isin(forms)].copy()
        merged = merged[merged["primary_document"].notna() & (merged["primary_document"].astype(str).str.len() > 0)]
        if tickers is not None:
            tset = set(tickers)
            merged = merged[merged["ticker"].isin(tset)]

        merged = merged.sort_values(["ticker", "filing_date", "accession_number"], ascending=[True, False, False])

        selected_frames: list[pd.DataFrame] = []
        for ticker, grp in merged.groupby("ticker", sort=True):
            for frm, lim in (("10-K", limit_10k), ("10-Q", limit_10q)):
                if frm not in forms:
                    continue
                sub = grp[grp["form"] == frm]
                if lim is not None:
                    sub = sub.head(lim)
                if not sub.empty:
                    selected_frames.append(sub)
        if not selected_frames:
            return pd.DataFrame()
        return pd.concat(selected_frames, ignore_index=True)

    def fetch_filing_document(
        self,
        ticker: str,
        cik: str,
        accession_number: str,
        form: str,
        filing_date: str,
        report_date: str | None,
        primary_document: str,
        force_refresh: bool = False,
        db_path: Path = DB_PATH,
    ) -> dict[str, Any]:
        """Download or load cached SEC filing HTML and persist provenance into filing_documents."""
        init_schema(db_path)
        retrieved_at = datetime.now(timezone.utc).isoformat()
        safe_doc = Path(primary_document).name
        dest_path = self.filings_dir / ticker / f"{accession_number}_{safe_doc}"
        filing_url = build_filing_document_url(cik, accession_number, primary_document)
        index_url = sec_filing_index_url(cik, accession_number)

        cal_quarter: str | None = None
        if report_date and re.match(r"^\d{4}-\d{2}-\d{2}$", str(report_date)[:10]):
            _, cal_quarter = _to_calendar_quarter(str(report_date)[:10])

        status = "error"
        byte_size = 0
        text_length = 0
        sha256_hex: str | None = None
        error_msg: str | None = None

        if dest_path.exists() and dest_path.stat().st_size > 0 and not force_refresh:
            raw_bytes = dest_path.read_bytes()
            status = "cached"
            byte_size = len(raw_bytes)
            sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
            text_length = len(html_to_clean_text(raw_bytes))
        else:
            self._respect_rate_limit()
            try:
                resp = self.session.get(filing_url, timeout=60)
                resp.raise_for_status()
                raw_bytes = resp.content
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_bytes(raw_bytes)
                status = "downloaded"
                byte_size = len(raw_bytes)
                sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
                text_length = len(html_to_clean_text(raw_bytes))
            except Exception as exc:
                status = "error"
                error_msg = str(exc)

        with db_session(db_path) as conn:
            conn.execute(
                """
                INSERT INTO filing_documents (
                    ticker, accession_number, form, filing_date, report_date,
                    calendar_quarter, primary_document, filing_url, index_url,
                    local_path, content_sha256, byte_size, text_length,
                    retrieval_status, retrieved_at, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticker, accession_number) DO UPDATE SET
                    form = excluded.form,
                    filing_date = excluded.filing_date,
                    report_date = excluded.report_date,
                    calendar_quarter = excluded.calendar_quarter,
                    primary_document = excluded.primary_document,
                    filing_url = excluded.filing_url,
                    index_url = excluded.index_url,
                    local_path = excluded.local_path,
                    content_sha256 = excluded.content_sha256,
                    byte_size = excluded.byte_size,
                    text_length = excluded.text_length,
                    retrieval_status = excluded.retrieval_status,
                    retrieved_at = excluded.retrieved_at,
                    error = excluded.error;
                """,
                (
                    ticker,
                    accession_number,
                    form,
                    filing_date,
                    report_date,
                    cal_quarter,
                    primary_document,
                    filing_url,
                    index_url,
                    str(dest_path) if status in ("cached", "downloaded") else None,
                    sha256_hex,
                    byte_size,
                    text_length,
                    status,
                    retrieved_at,
                    error_msg,
                ),
            )
            doc_id_row = conn.execute(
                "SELECT doc_id FROM filing_documents WHERE ticker = ? AND accession_number = ?;",
                (ticker, accession_number),
            ).fetchone()
            doc_id = int(doc_id_row[0]) if doc_id_row else None

            conn.execute(
                """
                INSERT INTO ingestion_log (
                    entity_key, dataset, status, source_url, retrieved_at, file_path, record_count, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    ticker,
                    f"sec_filing_{form}",
                    status,
                    filing_url,
                    retrieved_at,
                    str(dest_path) if status in ("cached", "downloaded") else None,
                    byte_size,
                    error_msg,
                ),
            )

        return {
            "doc_id": doc_id,
            "ticker": ticker,
            "accession_number": accession_number,
            "form": form,
            "filing_date": filing_date,
            "report_date": report_date,
            "calendar_quarter": cal_quarter,
            "filing_url": filing_url,
            "index_url": index_url,
            "local_path": str(dest_path) if status in ("cached", "downloaded") else None,
            "byte_size": byte_size,
            "text_length": text_length,
            "status": status,
            "error": error_msg,
        }

    def fetch_batch(
        self,
        db_path: Path = DB_PATH,
        tickers: Iterable[str] | None = None,
        forms: tuple[str, ...] = ("10-K", "10-Q"),
        limit_10k: int | None = 2,
        limit_10q: int | None = 2,
        force_refresh: bool = False,
    ) -> list[dict[str, Any]]:
        """Download or verify cached filing documents for target companies and forms."""
        targets = self.select_target_filings(
            db_path=db_path,
            tickers=tickers,
            forms=forms,
            limit_10k=limit_10k,
            limit_10q=limit_10q,
        )
        results: list[dict[str, Any]] = []
        for row in targets.itertuples(index=False):
            res = self.fetch_filing_document(
                ticker=str(row.ticker),
                cik=str(row.cik),
                accession_number=str(row.accession_number),
                form=str(row.form),
                filing_date=str(row.filing_date),
                report_date=str(row.report_date) if pd.notna(row.report_date) else None,
                primary_document=str(row.primary_document),
                force_refresh=force_refresh,
                db_path=db_path,
            )
            results.append(res)
        return results
