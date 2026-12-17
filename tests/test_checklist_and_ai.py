"""Tests for Phase 6: Configurable GAAP/SEC disclosure checklist and responsible AI helper."""

from __future__ import annotations

from pathlib import Path
import sqlite3

from src.config import DB_PATH
from src.controls.checklist import (
    populate_checklist_evidence,
    seed_checklist_items,
    update_checklist_evidence_status,
    upsert_checklist_item,
)
from src.disclosures.ai_assistant import get_ai_config, summarize_passage_responsibly
from src.storage.db import init_schema, read_table


def test_checklist_categories_and_regulatory_separation() -> None:
    items = read_table("disclosure_checklist_items", DB_PATH)
    expected_categories = {
        "Revenue recognition",
        "Cash and cash equivalents",
        "Accounts receivable",
        "Leases",
        "Debt",
        "Stock-based compensation",
        "Income taxes",
        "Earnings per share",
        "Segment reporting",
        "Commitments and contingencies",
        "Subsequent events",
        "Investments and fair value",
        "Credit losses and financial instruments",
        "Related-party transactions",
        "Liquidity and capital resources",
    }
    assert expected_categories.issubset(set(items["category"].unique()))
    assert set(items["item_type"].unique()) == {
        "Regulatory Requirement",
        "Analytical Review Suggestion",
    }
    assert (items["requires_judgment"] == 1).any()


def test_checklist_evidence_populated_and_not_auto_reviewed() -> None:
    ev = read_table("disclosure_evidence", DB_PATH)
    assert len(ev) >= 168
    assert set(ev["ticker"].unique()) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    assert set(ev["status"].unique()).issubset({"Present", "Missing", "Not Applicable", "Requires Review"})
    assert "Not Applicable" in set(ev[ev["form"] == "10-Q"]["status"].unique())


def test_configurable_checklist_and_status_management_isolated(tmp_path: Path) -> None:
    db_file = tmp_path / "chk_test.db"
    init_schema(db_file)
    seed_checklist_items(db_file)
    upsert_checklist_item(
        item_id="CUSTOM-01",
        category="Segment reporting",
        requirement_title="Verify ASU 2023-07 CODM significant segment expenses disclosure",
        requirement_description="Confirm significant segment expenses regularly provided to CODM are disclosed.",
        item_type="Regulatory Requirement",
        applicable_forms="10-K, 10-Q",
        regulatory_reference="ASC 280-10-50-26A",
        requires_judgment=True,
        db_path=db_file,
    )
    items = read_table("disclosure_checklist_items", db_path=db_file)
    assert "CUSTOM-01" in set(items["item_id"].tolist())

    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO companies VALUES ('PG', 'The Procter & Gamble Company', '0000080424', 'Consumer Staples', 'Household', 6, 'USD')"
        )
        conn.execute(
            """
            INSERT INTO disclosure_evidence (
                item_id, ticker, accession_number, form, calendar_quarter,
                status, evidence_text, filing_url, updated_at
            ) VALUES (
                'CUSTOM-01', 'PG', '0000080424-26-000103', '10-K', '2026Q2',
                'Requires Review', 'Note 2 Segment Information table.', 'https://www.sec.gov/Archives/edgar/data/80424/000008042426000103/pg-20260630.htm',
                '2026-12-13T00:00:00Z'
            )
            """
        )
        ev_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.commit()

    update_checklist_evidence_status(
        evidence_id=ev_id,
        status="Present",
        reviewer_comments="Verified CODM expense table in Note 2.",
        reviewed_by="Senior Accountant",
        review_progress="Complete",
        db_path=db_file,
    )
    ev_df = read_table("disclosure_evidence", db_path=db_file)
    assert ev_df.iloc[0]["status"] == "Present"
    assert ev_df.iloc[0]["reviewed_by"] == "Senior Accountant"
    assert ev_df.iloc[0]["review_date"] != ""
    assert ev_df.iloc[0]["review_progress"] == "Complete"


def test_ai_assistant_disabled_by_default_and_never_fabricates(monkeypatch) -> None:
    monkeypatch.delenv("TICKERBELL_AI_ENABLED", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = get_ai_config()
    assert cfg.enabled is False

    res = summarize_passage_responsibly(
        ticker="PG",
        form="10-K",
        accession_number="0000080424-26-000103",
        filing_url="https://www.sec.gov/Archives/edgar/data/80424/000008042426000103/pg-20260630.htm",
        task_label="Summarize revenue recognition policy",
        source_passage="Our revenue is primarily generated from the sale of finished product to customers. Revenue is recognized at a point in time.",
    )
    assert res["ai_used"] is False
    assert res["requires_human_verification"] is True
    assert res["source_accession"] == "0000080424-26-000103"
    assert "finished product" in res["source_excerpt"]
