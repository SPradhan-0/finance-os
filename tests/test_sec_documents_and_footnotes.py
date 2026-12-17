"""Tests for Phase 2: SEC filing document retrieval, footnote extraction, classification, and DB integrity."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.config import DB_PATH
from src.disclosures.footnotes import (
    classify_disclosure,
    extract_and_store_footnotes,
    parse_notes_from_text,
    search_disclosures,
)
from src.ingestion.sec_documents import SECDocumentFetcher, build_filing_document_url
from src.storage.db import init_schema, read_table
from src.storage.migrations import apply_migrations


def test_build_filing_document_url() -> None:
    url = build_filing_document_url("0000080424", "0000080424-26-000256", "pg-20260930.htm")
    assert url == "https://www.sec.gov/Archives/edgar/data/80424/000008042426000256/pg-20260930.htm"


def test_migrations_idempotent() -> None:
    second_run = apply_migrations(DB_PATH)
    assert second_run == []


def test_filing_documents_populated_for_all_six_companies() -> None:
    docs = read_table("filing_documents", DB_PATH)
    assert len(docs) >= 24
    assert set(docs["ticker"].unique()) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    assert set(docs["form"].unique()).issuperset({"10-K", "10-Q"})
    ok_docs = docs[docs["retrieval_status"].isin(["downloaded", "cached"])]
    assert len(ok_docs) >= 24
    assert ok_docs["content_sha256"].notna().all()
    assert ok_docs["filing_url"].str.startswith("https://www.sec.gov/Archives/edgar/data/").all()


def test_extracted_disclosures_cover_all_companies_and_common_categories() -> None:
    df = read_table("extracted_disclosures", DB_PATH)
    assert not df.empty
    assert set(df["ticker"].unique()) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    expected_cats = {
        "revenue_recognition",
        "stock_based_compensation",
        "operating_leases",
        "debt_and_interest",
        "income_taxes",
        "segment_reporting",
        "commitments_and_contingencies",
        "earnings_per_share",
    }
    assert expected_cats.issubset(set(df["category_key"].unique()))
    # Every company has 10-K disclosures across the original core eight categories.
    tenk = df[df["form"] == "10-K"]
    for ticker in ("PG", "CL", "KMB", "ADBE", "MSFT", "CRM"):
        t_cats = set(tenk[tenk["ticker"] == ticker]["category_key"].unique())
        assert expected_cats.issubset(t_cats), f"{ticker} missing 10-K categories: {expected_cats - t_cats}"

    assert (df["word_count"] > 10).all()
    assert df["filing_url"].str.startswith("https://www.sec.gov/Archives/edgar/data/").all()


def test_duplicate_prevention_on_re_extraction(tmp_path: Path) -> None:
    # Copy DB to temp path? No, verify idempotency on an isolated temp DB with sample filing
    db_file = tmp_path / "test_idempotency.db"
    init_schema(db_file)

    sample_html = b"""
    <html><body>
    <p>NOTES TO CONSOLIDATED FINANCIAL STATEMENTS</p>
    <p>Note 1: Summary of Significant Accounting Policies</p>
    <p>Revenue Recognition</p>
    <p>The Company recognizes revenue under ASC 606 when control of promised goods transfers to customers
    and performance obligations are satisfied based on transaction price.</p>
    <p>Note 2: Debt</p>
    <p>Long-term debt includes senior notes, revolving credit facilities, and commercial paper.
    Interest expense on borrowings was $120 million in 2026.</p>
    </body></html>
    """
    html_file = tmp_path / "sample-10k.htm"
    html_file.write_bytes(sample_html)

    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO companies VALUES ('PG', 'The Procter & Gamble Company', '0000080424', 'Consumer Staples', 'Household', 6, 'USD')"
        )
        conn.execute(
            "INSERT INTO sec_filings VALUES ('PG', '0000080424-26-000001', '10-K', '2026-08-04', '2026-06-30', 'sample-10k.htm')"
        )
        conn.execute(
            """
            INSERT INTO filing_documents (
                ticker, accession_number, form, filing_date, report_date, calendar_quarter,
                primary_document, filing_url, index_url, local_path, content_sha256,
                byte_size, text_length, retrieval_status, retrieved_at, error
            ) VALUES (
                'PG', '0000080424-26-000001', '10-K', '2026-08-04', '2026-06-30', '2026Q2',
                'sample-10k.htm', 'https://www.sec.gov/Archives/edgar/data/80424/000008042426000001/sample-10k.htm',
                'https://www.sec.gov/Archives/edgar/data/80424/000008042426000001/0000080424-26-000001-index.html',
                ?, 'abc', 100, 100, 'cached', '2026-08-04T00:00:00Z', NULL
            )
            """,
            (str(html_file),),
        )
        conn.commit()

    first = extract_and_store_footnotes(db_path=db_file)
    second = extract_and_store_footnotes(db_path=db_file)
    assert first["disclosures_stored"] >= 2
    assert second["disclosures_stored"] == first["disclosures_stored"]
    stored = read_table("extracted_disclosures", db_path=db_file)
    assert len(stored) == first["disclosures_stored"]
    assert stored.duplicated(subset=["ticker", "accession_number", "note_title", "category_key"]).sum() == 0


def test_parse_and_classify_helpers() -> None:
    sample_text = (
        "NOTES TO CONSOLIDATED FINANCIAL STATEMENTS\n"
        "NOTE 1. REVENUE\n"
        "Revenue recognition under ASC 606 reflects performance obligations and remaining performance obligation balances.\n"
        "NOTE 2. LEASES\n"
        "We have operating leases for office facilities with right-of-use assets and lease liabilities under ASC 842.\n"
    )
    notes = parse_notes_from_text(sample_text, form="10-K")
    assert len(notes) == 2
    cls_rev = classify_disclosure(notes[0]["note_title"], notes[0]["raw_text"])
    assert cls_rev[0]["category_key"] == "revenue_recognition"
    cls_lease = classify_disclosure(notes[1]["note_title"], notes[1]["raw_text"])
    assert cls_lease[0]["category_key"] == "operating_leases"


def test_investment_and_credit_loss_categories_classify_deterministically() -> None:
    investments = classify_disclosure(
        "Investments and Fair Value",
        "Marketable securities are measured at fair value using Level 1 and Level 2 observable inputs under ASC 820.",
    )
    assert investments[0]["category_key"] == "investments_and_fair_value"

    credit = classify_disclosure(
        "Credit Losses and Financial Instruments",
        "The allowance for credit losses reflects expected credit losses on trade receivables under ASC 326 and credit risk estimates.",
    )
    assert credit[0]["category_key"] == "credit_losses_and_financial_instruments"


def test_search_disclosures_filters() -> None:
    res = search_disclosures(
        query="performance obligation",
        tickers=["ADBE", "CRM"],
        category_keys=["revenue_recognition"],
        forms=["10-K"],
        db_path=DB_PATH,
    )
    assert not res.empty
    assert set(res["ticker"].unique()).issubset({"ADBE", "CRM"})
    assert (res["category_key"] == "revenue_recognition").all()
    assert (res["form"] == "10-K").all()


def test_missing_file_logs_failure(tmp_path: Path) -> None:
    db_file = tmp_path / "test_fail.db"
    init_schema(db_file)
    fetcher = SECDocumentFetcher(filings_dir=tmp_path / "filings")
    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO companies VALUES ('PG', 'The Procter & Gamble Company', '0000080424', 'Consumer Staples', 'Household', 6, 'USD')"
        )
        conn.execute(
            "INSERT INTO sec_filings VALUES ('PG', '0000080424-26-999999', '10-K', '2026-08-04', '2026-06-30', 'nonexistent.htm')"
        )
        conn.commit()
    res = fetcher.fetch_filing_document(
        ticker="PG",
        cik="0000080424",
        accession_number="0000080424-26-999999",
        form="10-K",
        filing_date="2026-08-04",
        report_date="2026-06-30",
        primary_document="nonexistent.htm",
        db_path=db_file,
    )
    assert res["status"] == "error"
    assert res["error"] is not None
    docs = read_table("filing_documents", db_path=db_file)
    assert docs.iloc[0]["retrieval_status"] == "error"


def test_restandardization_preserves_foreign_keyed_tables(tmp_path: Path) -> None:
    import shutil
    from src.storage.standardizer import run_standardization_and_load

    db_copy = tmp_path / "finance_os_copy.db"
    shutil.copy2(DB_PATH, db_copy)

    before_disc = len(read_table("extracted_disclosures", db_path=db_copy))
    before_mda = len(read_table("mda_sections", db_path=db_copy))
    before_ctrl = len(read_table("control_executions", db_path=db_copy))

    counts = run_standardization_and_load(ingestion_logs=None, db_path=db_copy)
    assert counts["standardized_financials"] == 330

    assert len(read_table("extracted_disclosures", db_path=db_copy)) == before_disc
    assert len(read_table("mda_sections", db_path=db_copy)) == before_mda
    assert len(read_table("control_executions", db_path=db_copy)) == before_ctrl
