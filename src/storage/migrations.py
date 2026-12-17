"""Database schema migrations and normalized expansion tables for TickerBell."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any

from src.config import DB_PATH


DISCLOSURE_CATEGORIES_SEED: tuple[dict[str, Any], ...] = (
    {
        "category_key": "revenue_recognition",
        "display_name": "Revenue Recognition",
        "asc_topic": "ASC 606",
        "description": "Revenue recognition policies, performance obligations, contract assets/liabilities, disaggregation, and remaining performance obligations.",
        "keywords": [
            "revenue recognition",
            "revenues",
            "contracts with customers",
            "asc 606",
            "performance obligation",
            "remaining performance obligation",
            "deferred revenue",
            "contract liability",
            "contract asset",
            "disaggregation of revenue",
            "transaction price",
        ],
        "sort_order": 1,
    },
    {
        "category_key": "stock_based_compensation",
        "display_name": "Stock-Based Compensation",
        "asc_topic": "ASC 718",
        "description": "Share-based compensation plans, RSUs, PSUs, stock options, ESPP, valuation assumptions, and unrecognized compensation cost.",
        "keywords": [
            "stock-based compensation",
            "share-based compensation",
            "stock-based award",
            "share-based payment",
            "restricted stock",
            "performance stock",
            "employee stock purchase",
            "stock options",
            "asc 718",
            "grant-date fair value",
            "unrecognized compensation",
        ],
        "sort_order": 2,
    },
    {
        "category_key": "operating_leases",
        "display_name": "Operating Leases",
        "asc_topic": "ASC 842",
        "description": "Operating and finance lease right-of-use assets, lease liabilities, weighted-average discount rate and lease term, and maturity schedule.",
        "keywords": [
            "leases",
            "operating lease",
            "finance lease",
            "right-of-use",
            "rou asset",
            "lease liability",
            "lease liabilities",
            "asc 842",
            "weighted-average remaining lease term",
            "lease cost",
        ],
        "sort_order": 3,
    },
    {
        "category_key": "debt_and_interest",
        "display_name": "Debt and Interest Expenses",
        "asc_topic": "ASC 470 / ASC 835",
        "description": "Short-term borrowings, commercial paper, senior notes, credit facilities, maturities, covenants, and interest expense.",
        "keywords": [
            "debt",
            "short-term borrowings",
            "long-term debt",
            "commercial paper",
            "credit facility",
            "credit facilities",
            "senior notes",
            "notes payable",
            "interest expense",
            "debt maturities",
            "revolving credit",
        ],
        "sort_order": 4,
    },
    {
        "category_key": "income_taxes",
        "display_name": "Income Taxes",
        "asc_topic": "ASC 740",
        "description": "Provision for income taxes, effective tax rate reconciliation, deferred tax assets/liabilities, valuation allowances, and uncertain tax positions.",
        "keywords": [
            "income taxes",
            "provision for income taxes",
            "effective tax rate",
            "deferred tax",
            "uncertain tax position",
            "unrecognized tax benefit",
            "valuation allowance",
            "asc 740",
            "tax cuts and jobs act",
            "pillar two",
        ],
        "sort_order": 5,
    },
    {
        "category_key": "segment_reporting",
        "display_name": "Segment Reporting",
        "asc_topic": "ASC 280",
        "description": "Operating and reportable segments, segment revenue and operating profit, chief operating decision maker (CODM), and geographic disaggregation.",
        "keywords": [
            "segment",
            "segments",
            "segment reporting",
            "segment information",
            "reportable segment",
            "operating segment",
            "chief operating decision maker",
            "codm",
            "geographic",
            "asc 280",
        ],
        "sort_order": 6,
    },
    {
        "category_key": "commitments_and_contingencies",
        "display_name": "Commitments and Contingencies",
        "asc_topic": "ASC 450 / ASC 440",
        "description": "Legal proceedings, litigation contingencies, purchase obligations, guarantees, indemnifications, and environmental or tax contingencies.",
        "keywords": [
            "commitments and contingencies",
            "contingencies",
            "legal proceedings",
            "litigation",
            "purchase obligations",
            "unconditional purchase",
            "guarantees",
            "indemnification",
            "loss contingency",
            "asc 450",
        ],
        "sort_order": 7,
    },
    {
        "category_key": "earnings_per_share",
        "display_name": "Earnings Per Share",
        "asc_topic": "ASC 260",
        "description": "Basic and diluted EPS calculation, weighted-average shares, dilutive securities, and anti-dilutive shares excluded.",
        "keywords": [
            "earnings per share",
            "net earnings per common share",
            "net income per share",
            "basic and diluted",
            "diluted shares",
            "weighted-average shares",
            "anti-dilutive",
            "antidilutive",
            "asc 260",
        ],
        "sort_order": 8,
    },
    {
        "category_key": "investments_and_fair_value",
        "display_name": "Investments and Fair Value",
        "asc_topic": "ASC 320 / ASC 321 / ASC 820",
        "description": "Investment balances, measurement basis, fair value hierarchy, valuation inputs, and related quantitative disclosures.",
        "keywords": ["marketable securities", "available-for-sale", "equity securities", "fair value", "level 1", "level 2", "level 3", "asc 820"],
        "sort_order": 9,
    },
    {
        "category_key": "credit_losses_and_financial_instruments",
        "display_name": "Credit Losses and Financial Instruments",
        "asc_topic": "ASC 326",
        "description": "Expected credit losses, trade receivables, debt securities, credit risk, and related allowance disclosures, where applicable.",
        "keywords": ["allowance for credit losses", "expected credit losses", "cecl", "trade receivables", "credit risk", "asc 326"],
        "sort_order": 10,
    },
)


def _ensure_migration_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        );
        """
    )


def _applied_versions(conn: sqlite3.Connection) -> set[int]:
    rows = conn.execute("SELECT version FROM schema_migrations;").fetchall()
    return {int(r[0]) for r in rows}


def _migration_001_core_unique_indexes(conn: sqlite3.Connection) -> None:
    """Ensure unique indexes exist on core tables so SQLite foreign keys are enforceable."""
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_companies_ticker_uq ON companies(ticker);"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_sec_filings_pk_uq ON sec_filings(ticker, accession_number);"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_sec_filings_form_date ON sec_filings(ticker, form, filing_date DESC);"
    )
    has_raw = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='raw_xbrl_facts';"
    ).fetchone()
    if has_raw:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_raw_xbrl_lookup ON raw_xbrl_facts(ticker, canonical_item, end_date);"
        )


def _migration_002_disclosure_and_control_tables(conn: sqlite3.Connection) -> None:
    """Create normalized tables for SEC filing documents, footnotes, MD&A, controls, checklists, and peer comparisons."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS filing_documents (
            doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            accession_number TEXT NOT NULL,
            form TEXT NOT NULL,
            filing_date TEXT NOT NULL,
            report_date TEXT,
            calendar_quarter TEXT,
            primary_document TEXT NOT NULL,
            filing_url TEXT NOT NULL,
            index_url TEXT NOT NULL,
            local_path TEXT,
            content_sha256 TEXT,
            byte_size INTEGER DEFAULT 0,
            text_length INTEGER DEFAULT 0,
            retrieval_status TEXT NOT NULL,
            retrieved_at TEXT NOT NULL,
            error TEXT,
            UNIQUE (ticker, accession_number),
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE,
            FOREIGN KEY (ticker, accession_number) REFERENCES sec_filings(ticker, accession_number) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_filing_docs_ticker_form ON filing_documents(ticker, form, filing_date DESC);

        CREATE TABLE IF NOT EXISTS disclosure_categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_key TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            asc_topic TEXT NOT NULL,
            description TEXT NOT NULL,
            keywords_json TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS extracted_disclosures (
            disclosure_id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            accession_number TEXT NOT NULL,
            form TEXT NOT NULL,
            filing_date TEXT NOT NULL,
            report_date TEXT,
            calendar_quarter TEXT,
            note_number TEXT,
            note_title TEXT NOT NULL,
            category_key TEXT NOT NULL,
            classification_method TEXT NOT NULL DEFAULT 'deterministic_rules',
            classification_confidence REAL NOT NULL DEFAULT 1.0,
            matched_keywords_json TEXT NOT NULL DEFAULT '[]',
            raw_text TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            char_start INTEGER,
            char_end INTEGER,
            filing_url TEXT NOT NULL,
            ai_summary TEXT,
            ai_status TEXT NOT NULL DEFAULT 'not_generated',
            extracted_at TEXT NOT NULL,
            UNIQUE (ticker, accession_number, note_title, category_key),
            FOREIGN KEY (doc_id) REFERENCES filing_documents(doc_id) ON DELETE CASCADE,
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE,
            FOREIGN KEY (category_key) REFERENCES disclosure_categories(category_key)
        );
        CREATE INDEX IF NOT EXISTS idx_disclosures_ticker_cat ON extracted_disclosures(ticker, category_key, filing_date DESC);
        CREATE INDEX IF NOT EXISTS idx_disclosures_quarter ON extracted_disclosures(ticker, calendar_quarter);

        CREATE TABLE IF NOT EXISTS mda_sections (
            mda_id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            accession_number TEXT NOT NULL,
            form TEXT NOT NULL,
            filing_date TEXT NOT NULL,
            report_date TEXT,
            calendar_quarter TEXT,
            section_title TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            filing_url TEXT NOT NULL,
            topics_json TEXT NOT NULL DEFAULT '{}',
            extracted_at TEXT NOT NULL,
            UNIQUE (ticker, accession_number, section_title),
            FOREIGN KEY (doc_id) REFERENCES filing_documents(doc_id) ON DELETE CASCADE,
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_mda_ticker_date ON mda_sections(ticker, filing_date DESC);

        CREATE TABLE IF NOT EXISTS mda_financial_references (
            ref_id INTEGER PRIMARY KEY AUTOINCREMENT,
            mda_id INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            calendar_quarter TEXT,
            topic TEXT NOT NULL,
            metric_name TEXT NOT NULL,
            reported_value REAL,
            reported_yoy_pct REAL,
            prior_value REAL,
            extracted_passage TEXT,
            driver_keywords_json TEXT NOT NULL DEFAULT '[]',
            explanation_found INTEGER NOT NULL DEFAULT 0,
            direction_match_status TEXT NOT NULL DEFAULT 'Not Evaluated',
            ai_interpretation TEXT,
            ai_verified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE (mda_id, topic, metric_name),
            FOREIGN KEY (mda_id) REFERENCES mda_sections(mda_id) ON DELETE CASCADE,
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_mda_refs_ticker_q ON mda_financial_references(ticker, calendar_quarter);

        CREATE TABLE IF NOT EXISTS control_definitions (
            control_id TEXT PRIMARY KEY,
            control_name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            control_objective TEXT NOT NULL,
            frequency TEXT NOT NULL DEFAULT 'Quarterly',
            threshold_description TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS control_executions (
            execution_id INTEGER PRIMARY KEY AUTOINCREMENT,
            control_id TEXT NOT NULL,
            ticker TEXT NOT NULL,
            calendar_quarter TEXT,
            period_end_date TEXT,
            accession_number TEXT,
            filing_url TEXT,
            executed_at TEXT NOT NULL,
            expected_result TEXT NOT NULL,
            actual_result TEXT NOT NULL,
            variance_value REAL,
            variance_pct REAL,
            status TEXT NOT NULL CHECK (status IN ('PASS', 'FAIL', 'WARN', 'NOT_RUN')),
            supporting_evidence TEXT NOT NULL,
            exception_description TEXT,
            FOREIGN KEY (control_id) REFERENCES control_definitions(control_id),
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_ctrl_exec_lookup ON control_executions(control_id, ticker, calendar_quarter);

        CREATE TABLE IF NOT EXISTS reconciliation_results (
            recon_id INTEGER PRIMARY KEY AUTOINCREMENT,
            execution_id INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            calendar_quarter TEXT NOT NULL,
            period_end_date TEXT NOT NULL,
            accession_number TEXT,
            filing_url TEXT,
            line_item TEXT NOT NULL,
            source_basis TEXT NOT NULL,
            source_value REAL,
            target_value REAL,
            variance_value REAL,
            variance_pct REAL,
            status TEXT NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL,
            UNIQUE (execution_id, ticker, calendar_quarter, line_item),
            FOREIGN KEY (execution_id) REFERENCES control_executions(execution_id) ON DELETE CASCADE,
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS control_exceptions (
            exception_id INTEGER PRIMARY KEY AUTOINCREMENT,
            execution_id INTEGER NOT NULL UNIQUE,
            control_id TEXT NOT NULL,
            ticker TEXT NOT NULL,
            calendar_quarter TEXT,
            severity TEXT NOT NULL DEFAULT 'Medium',
            exception_status TEXT NOT NULL DEFAULT 'Open' CHECK (exception_status IN ('Open', 'Under Investigation', 'Resolved', 'Accepted')),
            exception_description TEXT NOT NULL,
            investigation_notes TEXT DEFAULT '',
            resolution_notes TEXT DEFAULT '',
            opened_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            resolved_at TEXT,
            FOREIGN KEY (execution_id) REFERENCES control_executions(execution_id) ON DELETE CASCADE,
            FOREIGN KEY (control_id) REFERENCES control_definitions(control_id),
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS review_documentation (
            review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL CHECK (entity_type IN ('control_execution', 'control_exception', 'checklist_evidence')),
            entity_id INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            calendar_quarter TEXT,
            prepared_by TEXT DEFAULT '',
            reviewed_by TEXT DEFAULT '',
            review_date TEXT DEFAULT '',
            review_comments TEXT DEFAULT '',
            approval_status TEXT NOT NULL DEFAULT 'Pending Review' CHECK (approval_status IN ('Pending Review', 'Approved', 'Changes Requested', 'Rejected')),
            updated_at TEXT NOT NULL,
            UNIQUE (entity_type, entity_id),
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS disclosure_checklist_items (
            item_id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            requirement_title TEXT NOT NULL,
            requirement_description TEXT NOT NULL,
            item_type TEXT NOT NULL CHECK (item_type IN ('Regulatory Requirement', 'Analytical Review Suggestion')),
            applicable_forms TEXT NOT NULL,
            regulatory_reference TEXT NOT NULL,
            requires_judgment INTEGER NOT NULL DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            sort_order INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS disclosure_evidence (
            evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id TEXT NOT NULL,
            ticker TEXT NOT NULL,
            accession_number TEXT NOT NULL,
            form TEXT NOT NULL,
            calendar_quarter TEXT,
            status TEXT NOT NULL DEFAULT 'Requires Review' CHECK (status IN ('Present', 'Missing', 'Not Applicable', 'Requires Review')),
            evidence_text TEXT DEFAULT '',
            disclosure_id INTEGER,
            filing_url TEXT,
            reviewer_comments TEXT DEFAULT '',
            reviewed_by TEXT DEFAULT '',
            review_date TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE (item_id, ticker, accession_number),
            FOREIGN KEY (item_id) REFERENCES disclosure_checklist_items(item_id) ON DELETE CASCADE,
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE,
            FOREIGN KEY (disclosure_id) REFERENCES extracted_disclosures(disclosure_id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS peer_disclosure_comparisons (
            comparison_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_key TEXT NOT NULL,
            ticker TEXT NOT NULL,
            accession_number TEXT NOT NULL,
            form TEXT NOT NULL,
            filing_date TEXT NOT NULL,
            calendar_quarter TEXT,
            filing_url TEXT NOT NULL,
            policy_summary TEXT NOT NULL,
            timing_or_terms TEXT NOT NULL,
            quantitative_highlights_json TEXT NOT NULL DEFAULT '{}',
            key_phrases_json TEXT NOT NULL DEFAULT '[]',
            yoy_language_similarity REAL,
            yoy_change_summary TEXT,
            excerpt_text TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            UNIQUE (category_key, ticker, accession_number),
            FOREIGN KEY (category_key) REFERENCES disclosure_categories(category_key),
            FOREIGN KEY (ticker) REFERENCES companies(ticker) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_peer_comp_cat ON peer_disclosure_comparisons(category_key, ticker, filing_date DESC);
        """
    )


def _seed_disclosure_categories(conn: sqlite3.Connection) -> None:
    for item in DISCLOSURE_CATEGORIES_SEED:
        conn.execute(
            """
            INSERT INTO disclosure_categories (
                category_key, display_name, asc_topic, description, keywords_json, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(category_key) DO UPDATE SET
                display_name = excluded.display_name,
                asc_topic = excluded.asc_topic,
                description = excluded.description,
                keywords_json = excluded.keywords_json,
                sort_order = excluded.sort_order;
            """,
            (
                item["category_key"],
                item["display_name"],
                item["asc_topic"],
                item["description"],
                json.dumps(item["keywords"]),
                item["sort_order"],
            ),
        )


def _migration_004_exception_change_history(conn: sqlite3.Connection) -> None:
    """Preserve an append-only record of edits to exception status and investigation notes."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS control_exception_history (
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            exception_id INTEGER NOT NULL,
            changed_at TEXT NOT NULL,
            changed_by TEXT NOT NULL,
            old_status TEXT NOT NULL,
            new_status TEXT NOT NULL,
            old_investigation_notes TEXT NOT NULL DEFAULT '',
            new_investigation_notes TEXT NOT NULL DEFAULT '',
            old_resolution_notes TEXT NOT NULL DEFAULT '',
            new_resolution_notes TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (exception_id) REFERENCES control_exceptions(exception_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_exception_history_lookup
            ON control_exception_history(exception_id, changed_at DESC);
        """
    )


def _migration_006_checklist_review_progress(conn: sqlite3.Connection) -> None:
    """Separate automated evidence finding from human checklist review progress."""
    columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(disclosure_evidence);")}
    if "review_progress" not in columns:
        conn.execute(
            """ALTER TABLE disclosure_evidence ADD COLUMN review_progress TEXT NOT NULL
               DEFAULT 'Not Started'
               CHECK (review_progress IN ('Not Started', 'In Progress', 'Complete', 'Not Applicable'));"""
        )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_disclosure_evidence_review ON disclosure_evidence(ticker, review_progress, calendar_quarter);"
    )


MIGRATIONS: tuple[tuple[int, str, Any], ...] = (
    (1, "core_unique_indexes", _migration_001_core_unique_indexes),
    (2, "disclosure_and_control_tables", _migration_002_disclosure_and_control_tables),
    (3, "seed_disclosure_categories", _seed_disclosure_categories),
    (4, "exception_change_history", _migration_004_exception_change_history),
    (5, "expanded_disclosure_categories", _seed_disclosure_categories),
    (6, "checklist_review_progress", _migration_006_checklist_review_progress),
)


def apply_migrations(db_path: Path = DB_PATH) -> list[str]:
    """Apply all pending SQLite schema migrations idempotently and return applied names."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    applied_now: list[str] = []
    try:
        _ensure_migration_table(conn)
        done = _applied_versions(conn)
        for version, name, fn in MIGRATIONS:
            if version in done:
                continue
            fn(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?);",
                (version, name, datetime.now(timezone.utc).isoformat()),
            )
            applied_now.append(f"{version:03d}_{name}")
        conn.commit()
    finally:
        conn.close()
    return applied_now
