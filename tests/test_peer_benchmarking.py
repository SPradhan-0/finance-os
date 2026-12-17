"""Tests for Phase 4: Peer disclosure benchmarking across companies and periods."""

from __future__ import annotations

import json

from src.config import DB_PATH
from src.disclosures.benchmarking import (
    build_peer_disclosure_benchmarks,
    compare_peers_on_topic,
)
from src.storage.db import read_table


def test_peer_disclosure_comparisons_populated() -> None:
    df = read_table("peer_disclosure_comparisons", DB_PATH)
    assert len(df) >= 90
    assert set(df["ticker"].unique()) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    assert df["filing_url"].str.startswith("https://www.sec.gov/Archives/edgar/data/").all()
    assert df.duplicated(subset=["category_key", "ticker", "accession_number"]).sum() == 0


def test_compare_pg_msft_crm_revenue_recognition() -> None:
    res = compare_peers_on_topic(
        "revenue_recognition",
        tickers=["PG", "MSFT", "CRM"],
        form="10-K",
        latest_only=True,
        db_path=DB_PATH,
    )
    tbl = res["peer_table"]
    assert set(tbl["ticker"].tolist()) == {"PG", "MSFT", "CRM"}
    assert "performance obligation" in res["common_themes"]
    assert not res["similarity_matrix"].empty
    assert "noncompliance" in res["disclaimer"].lower()
    for row in tbl.itertuples(index=False):
        assert len(row.policy_summary) > 20
        assert len(row.timing_or_terms) > 20
        quant = json.loads(row.quantitative_highlights_json)
        assert "db_metric_value" in quant
        assert row.yoy_language_similarity is not None


def test_compare_all_six_peers_across_categories() -> None:
    cats = read_table("disclosure_categories", DB_PATH)["category_key"].tolist()
    conditional_topics = {"credit_losses_and_financial_instruments"}
    for cat in cats:
        res = compare_peers_on_topic(cat, form="10-K", latest_only=True, db_path=DB_PATH)
        if cat in conditional_topics:
            assert 0 < len(res["peer_table"]) <= 6, f"Expected available, applicable peers for {cat}"
        else:
            assert len(res["peer_table"]) == 6, f"Expected all 6 peers in 10-K for {cat}"


def test_benchmark_rebuild_is_idempotent() -> None:
    before = len(read_table("peer_disclosure_comparisons", DB_PATH))
    build_peer_disclosure_benchmarks(db_path=DB_PATH)
    after = len(read_table("peer_disclosure_comparisons", DB_PATH))
    assert after == before
