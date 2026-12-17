"""Tests for Phase 3: MD&A extraction, driver linkage, and period comparisons."""

from __future__ import annotations

import pandas as pd

from src.config import DB_PATH
from src.disclosures.mda import (
    extract_and_store_mda,
    extract_mda_from_text,
    extract_topic_explanation,
    get_mda_comparison,
    MDA_TOPIC_SPECS,
)
from src.storage.db import read_table


def test_mda_sections_extracted_for_all_24_filings() -> None:
    mda = read_table("mda_sections", DB_PATH)
    assert len(mda) >= 24
    assert set(mda["ticker"].unique()) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    assert (mda["word_count"] > 1000).all()
    assert mda["filing_url"].str.startswith("https://www.sec.gov/Archives/edgar/data/").all()


def test_mda_financial_references_linked_and_honest() -> None:
    refs = read_table("mda_financial_references", DB_PATH)
    assert len(refs) >= 24 * 7
    expected_topics = {
        "revenue",
        "operating_expenses",
        "profitability",
        "liquidity",
        "cash_flows",
        "capital_expenditures",
        "debt",
    }
    assert set(refs["topic"].unique()) == expected_topics

    # Rows where explanation_found == 0 must not fabricate an extracted_passage
    not_found = refs[refs["explanation_found"] == 0]
    if not not_found.empty:
        assert not_found["extracted_passage"].isna().all()
        assert not_found["direction_match_status"].str.contains("Explanation Not Found", na=False).all()

    # Rows where explanation_found == 1 must have non-empty extracted_passage
    found = refs[refs["explanation_found"] == 1]
    assert not found.empty
    assert found["extracted_passage"].notna().all()
    assert (found["extracted_passage"].str.len() > 20).all()


def test_get_mda_comparison_across_periods() -> None:
    comp = get_mda_comparison("PG", topic="revenue", db_path=DB_PATH)
    assert len(comp) >= 2
    assert comp["reported_value"].notna().all()
    assert comp["filing_url"].notna().all()
    assert "warrants_review" in comp.columns


def test_extract_topic_explanation_does_not_fabricate() -> None:
    rev_spec = next(s for s in MDA_TOPIC_SPECS if s.topic == "revenue")
    res = extract_topic_explanation("This paragraph discusses unrelated office leases only.", rev_spec)
    assert res["explanation_found"] == 0
    assert res["extracted_passage"] is None
    assert res["driver_keywords"] == []


def test_extract_mda_from_text_unit() -> None:
    sample = (
        "Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations\n"
        + "\n".join(["Revenue increased 12% driven by strong cloud subscription growth."] * 20)
        + "\nItem 7A. Quantitative and Qualitative Disclosures About Market Risk\n"
    )
    out = extract_mda_from_text(sample, form="10-K")
    assert out is not None
    assert "Item 7" in out["section_title"]
    assert out["topic_hits"]["revenue"] >= 1
