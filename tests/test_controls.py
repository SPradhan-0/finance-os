"""Tests for Phase 5: SOX-inspired internal controls, tie-outs, exceptions, and review workflow."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import pytest

from src.config import DB_PATH
from src.controls.framework import (
    run_internal_controls,
    seed_control_definitions,
    submit_review_decision,
    update_exception_status,
)
from src.storage.db import init_schema, read_table


def test_control_definitions_and_executions_populated() -> None:
    defs = read_table("control_definitions", DB_PATH)
    assert len(defs) == 8
    execs = read_table("control_executions", DB_PATH)
    assert len(execs) >= 48
    assert set(execs["ticker"].unique()) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}
    # No control execution is ever automatically marked Approved
    reviews = read_table("review_documentation", DB_PATH)
    assert not reviews.empty
    assert (reviews["approval_status"] != "Approved").all()


def test_reconciliation_results_tie_to_sec_filings() -> None:
    rr = read_table("reconciliation_results", DB_PATH)
    assert len(rr) >= 24
    assert (rr["status"] == "PASS").all()
    assert (rr["variance_value"].abs() < 1.0).all()
    assert rr["filing_url"].notna().all()


def test_exception_management_and_review_workflow_isolated(tmp_path: Path) -> None:
    db_file = tmp_path / "ctrl_test.db"
    init_schema(db_file)
    seed_control_definitions(db_file)
    now = "2026-12-13T00:00:00Z"
    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO companies VALUES ('PG', 'The Procter & Gamble Company', '0000080424', 'Consumer Staples', 'Household', 6, 'USD')"
        )
        conn.execute(
            """
            INSERT INTO control_executions (
                control_id, ticker, calendar_quarter, period_end_date, accession_number,
                filing_url, executed_at, expected_result, actual_result, variance_value,
                variance_pct, status, supporting_evidence, exception_description
            ) VALUES (
                'CTRL-06', 'PG', '2026Q3', '2026-09-30', '0000080424-26-000256',
                'https://www.sec.gov/Archives/edgar/data/80424/000008042426000256/0000080424-26-000256-index.html',
                ?, '0 failures', '1 failure', 1.0, 1.5, 'FAIL', 'Test evidence', 'Simulated test exception'
            )
            """,
            (now,),
        )
        exec_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            """
            INSERT INTO control_exceptions (
                execution_id, control_id, ticker, calendar_quarter, severity,
                exception_status, exception_description, opened_at, updated_at
            ) VALUES (?, 'CTRL-06', 'PG', '2026Q3', 'High', 'Open', 'Simulated test exception', ?, ?)
            """,
            (exec_id, now, now),
        )
        exc_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.commit()

    update_exception_status(
        exception_id=exc_id,
        exception_status="Resolved",
        investigation_notes="Verified noncontrolling interest balance in Balance Sheet.",
        resolution_notes="Reconciled and closed.",
        changed_by="Test Reviewer",
        db_path=db_file,
    )
    exc_df = read_table("control_exceptions", db_path=db_file)
    assert exc_df.iloc[0]["exception_status"] == "Resolved"
    assert exc_df.iloc[0]["resolved_at"] is not None
    history = read_table("control_exception_history", db_path=db_file)
    assert len(history) == 1
    assert history.iloc[0]["old_status"] == "Open"
    assert history.iloc[0]["new_status"] == "Resolved"
    assert history.iloc[0]["changed_by"] == "Test Reviewer"

    # Approval requires an explicit reviewer name
    with pytest.raises(ValueError):
        submit_review_decision(
            entity_type="control_execution",
            entity_id=exec_id,
            ticker="PG",
            calendar_quarter="2026Q3",
            prepared_by="Analyst A",
            reviewed_by="",
            review_comments="Looks good",
            approval_status="Approved",
            db_path=db_file,
        )

    submit_review_decision(
        entity_type="control_execution",
        entity_id=exec_id,
        ticker="PG",
        calendar_quarter="2026Q3",
        prepared_by="Analyst A",
        reviewed_by="Controller B",
        review_comments="Reviewed supporting workpaper.",
        approval_status="Approved",
        db_path=db_file,
    )
    rev_df = read_table("review_documentation", db_path=db_file)
    assert rev_df.iloc[0]["approval_status"] == "Approved"
    assert rev_df.iloc[0]["reviewed_by"] == "Controller B"
