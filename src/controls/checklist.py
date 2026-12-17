"""Module Four: Configurable GAAP and SEC disclosure checklist with filing evidence linking."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any, Iterable
import pandas as pd

from src.config import DB_PATH
from src.ingestion.sec_documents import html_to_clean_text
from src.storage.db import db_session, init_schema, read_table


CHECKLIST_ITEMS_SEED: tuple[dict[str, Any], ...] = (
    # Revenue recognition
    {
        "item_id": "REV-01",
        "category": "Revenue recognition",
        "requirement_title": "Disaggregation of revenue and performance obligation policies",
        "requirement_description": "Disclose revenue recognition timing (point in time vs. over time), performance obligations, and disaggregation of revenue from contracts with customers.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 606-10-50-5; ASC 606-10-50-12",
        "requires_judgment": 0,
        "sort_order": 1,
        "linked_category_key": "revenue_recognition",
        "evidence_keywords": ("performance obligation", "revenue", "net sales"),
    },
    {
        "item_id": "REV-02",
        "category": "Revenue recognition",
        "requirement_title": "Contract balances, deferred revenue, and remaining performance obligations (RPO)",
        "requirement_description": "Disclose contract assets/liabilities (deferred/unearned revenue) and transaction price allocated to remaining performance obligations where material and applicable.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 606-10-50-8; ASC 606-10-50-13",
        "requires_judgment": 1,
        "sort_order": 2,
        "linked_category_key": "revenue_recognition",
        "evidence_keywords": ("unearned revenue", "deferred revenue", "remaining performance obligation", "contract liability", "trade promotions"),
    },
    # Cash and cash equivalents
    {
        "item_id": "CASH-01",
        "category": "Cash and cash equivalents",
        "requirement_title": "Definition of cash equivalents and restricted cash policy",
        "requirement_description": "Disclose accounting policy defining cash equivalents (typically original maturities of three months or less) and reconciliation of cash and restricted cash.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K",
        "regulatory_reference": "ASC 230-10-50-1; ASC 230-10-50-8; Reg S-X Rule 5-02(1)",
        "requires_judgment": 0,
        "sort_order": 3,
        "linked_category_key": None,
        "evidence_keywords": ("cash and cash equivalents", "three months or less", "highly liquid"),
    },
    # Accounts receivable
    {
        "item_id": "AR-01",
        "category": "Accounts receivable",
        "requirement_title": "Allowance for credit losses and trade receivables policy",
        "requirement_description": "Disclose basis of accounting for accounts receivable and methodology/allowance for expected credit losses where material.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K",
        "regulatory_reference": "ASC 326-20-50; Reg S-X Rule 5-02(3)",
        "requires_judgment": 1,
        "sort_order": 4,
        "linked_category_key": None,
        "evidence_keywords": ("accounts receivable", "allowance for credit losses", "allowance for doubtful", "credit risk"),
    },
    # Leases
    {
        "item_id": "LEASE-01",
        "category": "Leases",
        "requirement_title": "Operating and finance lease ROU assets, liabilities, and maturity schedule",
        "requirement_description": "Disclose lease cost, ROU assets, lease liabilities, weighted-average remaining lease term and discount rate, and maturity analysis of lease liabilities.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 842-20-50-4; ASC 842-20-50-6",
        "requires_judgment": 0,
        "sort_order": 5,
        "linked_category_key": "operating_leases",
        "evidence_keywords": ("operating lease", "right-of-use", "lease liabilities"),
    },
    # Debt
    {
        "item_id": "DEBT-01",
        "category": "Debt",
        "requirement_title": "Debt carrying amounts, interest rates, maturities, and credit facilities",
        "requirement_description": "Disclose principal terms, interest rates, maturities over the next five years, short-term borrowings, and unused credit lines/covenants.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 470-10-50; Reg S-X Rule 5-02(19)-(22)",
        "requires_judgment": 0,
        "sort_order": 6,
        "linked_category_key": "debt_and_interest",
        "evidence_keywords": ("long-term debt", "senior notes", "commercial paper", "credit facility", "interest expense"),
    },
    # Stock-based compensation
    {
        "item_id": "SBC-01",
        "category": "Stock-based compensation",
        "requirement_title": "Share-based payment plans, valuation assumptions, and unrecognized expense",
        "requirement_description": "Disclose nature and terms of equity award plans, valuation methodology/assumptions, total compensation cost recognized, and unrecognized compensation cost with weighted-average period.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 718-10-50-1; ASC 718-10-50-2",
        "requires_judgment": 0,
        "sort_order": 7,
        "linked_category_key": "stock_based_compensation",
        "evidence_keywords": ("stock-based compensation", "share-based compensation", "restricted stock", "unrecognized"),
    },
    # Income taxes
    {
        "item_id": "TAX-01",
        "category": "Income taxes",
        "requirement_title": "Income tax provision, effective tax rate reconciliation, and deferred taxes",
        "requirement_description": "Disclose components of tax expense, statutory-to-effective tax rate reconciliation (annual), significant deferred tax assets/liabilities, valuation allowances, and unrecognized tax benefits.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 740-10-50-2; ASC 740-10-50-12; ASC 740-10-50-15",
        "requires_judgment": 1,
        "sort_order": 8,
        "linked_category_key": "income_taxes",
        "evidence_keywords": ("income tax", "effective tax rate", "deferred tax", "unrecognized tax"),
    },
    # Earnings per share
    {
        "item_id": "EPS-01",
        "category": "Earnings per share",
        "requirement_title": "Basic and diluted EPS reconciliation and anti-dilutive securities",
        "requirement_description": "Disclose reconciliation of numerators and denominators of basic and diluted EPS and securities potentially dilutive in the future that were excluded as anti-dilutive.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 260-10-50-1",
        "requires_judgment": 0,
        "sort_order": 9,
        "linked_category_key": "earnings_per_share",
        "evidence_keywords": ("earnings per share", "weighted-average", "diluted", "anti-dilutive", "antidilutive"),
    },
    # Segment reporting
    {
        "item_id": "SEG-01",
        "category": "Segment reporting",
        "requirement_title": "Reportable segments, CODM, significant segment expenses, and geographic data",
        "requirement_description": "Disclose factors used to identify reportable segments, CODM title/basis, segment revenue and profit/loss, significant segment expenses (ASU 2023-07), and geographic revenues.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 280-10-50-21; ASC 280-10-50-22; ASC 280-10-50-41",
        "requires_judgment": 1,
        "sort_order": 10,
        "linked_category_key": "segment_reporting",
        "evidence_keywords": ("segment", "chief operating decision maker", "codm", "reportable", "geographic"),
    },
    # Commitments and contingencies
    {
        "item_id": "CONT-01",
        "category": "Commitments and contingencies",
        "requirement_title": "Loss contingencies, legal proceedings, and unconditional purchase obligations",
        "requirement_description": "Disclose nature of accrued and reasonably possible loss contingencies (and range of loss or statement that estimate cannot be made) plus material unconditional purchase obligations.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 450-20-50-3; ASC 450-20-50-4; ASC 440-10-50; Reg S-K Item 103",
        "requires_judgment": 1,
        "sort_order": 11,
        "linked_category_key": "commitments_and_contingencies",
        "evidence_keywords": ("commitments", "contingencies", "legal", "litigation", "purchase obligations"),
    },
    # Subsequent events
    {
        "item_id": "SUB-01",
        "category": "Subsequent events",
        "requirement_title": "Evaluation and disclosure of material nonrecognized subsequent events",
        "requirement_description": "Evaluate subsequent events through the date financial statements are issued; disclose nature and financial effect estimate (or statement that estimate cannot be made) for material nonrecognized events.",
        "item_type": "Regulatory Requirement",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "ASC 855-10-50-1; ASC 855-10-50-2",
        "requires_judgment": 1,
        "sort_order": 12,
        "linked_category_key": None,
        "evidence_keywords": ("subsequent event", "subsequent events"),
    },
    # Analytical Review Suggestions (clearly separated from regulatory requirements)
    {
        "item_id": "ANL-01",
        "category": "Revenue recognition",
        "requirement_title": "Cross-check MD&A revenue commentary against footnote disaggregation and XBRL totals",
        "requirement_description": "Analytical review procedure: confirm revenue drivers cited in Item 7 / Item 2 MD&A align with segment/disaggregated revenue tables and standardized XBRL revenue.",
        "item_type": "Analytical Review Suggestion",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "TickerBell Analytical Review Procedure (cf. Reg S-K Item 303)",
        "requires_judgment": 1,
        "sort_order": 13,
        "linked_category_key": "revenue_recognition",
        "evidence_keywords": ("revenue", "net sales"),
    },
    {
        "item_id": "ANL-02",
        "category": "Income taxes",
        "requirement_title": "Review effective tax rate volatility and tax-law changes across peers",
        "requirement_description": "Analytical review procedure: evaluate significant effective tax rate movements (e.g., Pillar Two, OBBBA, R&D capitalization) against peer disclosures.",
        "item_type": "Analytical Review Suggestion",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "TickerBell Analytical Review Procedure",
        "requires_judgment": 1,
        "sort_order": 14,
        "linked_category_key": "income_taxes",
        "evidence_keywords": ("effective tax rate", "income tax"),
    },
    {
        "item_id": "ANL-03",
        "category": "Investments and fair value",
        "requirement_title": "Review investment classification and fair-value measurement evidence",
        "requirement_description": "Analytical review procedure: inspect investment types, measurement basis, fair-value hierarchy, valuation inputs, and reported changes where applicable.",
        "item_type": "Analytical Review Suggestion",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "Review suggestion; confirm current ASC 320/321/820 and SEC applicability",
        "requires_judgment": 1,
        "sort_order": 15,
        "linked_category_key": "investments_and_fair_value",
        "evidence_keywords": ("marketable securities", "fair value", "available-for-sale", "equity securities"),
    },
    {
        "item_id": "ANL-04",
        "category": "Credit losses and financial instruments",
        "requirement_title": "Review credit-loss exposure and allowance disclosures where applicable",
        "requirement_description": "Analytical review procedure: inspect receivable and debt-security credit risks, allowance methodology, and quantitative changes. Applicability depends on the company's instruments and circumstances.",
        "item_type": "Analytical Review Suggestion",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "Review suggestion; confirm current ASC 326 and SEC applicability",
        "requires_judgment": 1,
        "sort_order": 16,
        "linked_category_key": "credit_losses_and_financial_instruments",
        "evidence_keywords": ("allowance for credit losses", "expected credit losses", "credit risk", "receivables"),
    },
    {
        "item_id": "ANL-05",
        "category": "Related-party transactions",
        "requirement_title": "Review related-party transactions and balances",
        "requirement_description": "Analytical review procedure: inspect identified related-party relationships, transactions, balances, and terms; determine applicable disclosures through professional review.",
        "item_type": "Analytical Review Suggestion",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "Review suggestion; consider ASC 850 and applicable SEC requirements",
        "requires_judgment": 1,
        "sort_order": 17,
        "linked_category_key": None,
        "evidence_keywords": ("related party", "related parties", "affiliate transaction"),
    },
    {
        "item_id": "ANL-06",
        "category": "Liquidity and capital resources",
        "requirement_title": "Compare liquidity discussion with cash, debt, and cash-flow trends",
        "requirement_description": "Analytical review procedure: compare management's liquidity and capital resources discussion with reported cash, debt, operating cash flow, and known financing activity.",
        "item_type": "Analytical Review Suggestion",
        "applicable_forms": "10-K, 10-Q",
        "regulatory_reference": "Review suggestion; consider Regulation S-K Item 303",
        "requires_judgment": 1,
        "sort_order": 18,
        "linked_category_key": None,
        "evidence_keywords": ("liquidity", "capital resources", "cash flows", "debt", "financing"),
    },
)

_SEED_META_BY_ID: dict[str, dict[str, Any]] = {x["item_id"]: x for x in CHECKLIST_ITEMS_SEED}


def seed_checklist_items(db_path: Path = DB_PATH) -> None:
    """Seed configurable GAAP & SEC disclosure checklist items idempotently."""
    init_schema(db_path)
    with db_session(db_path) as conn:
        for item in CHECKLIST_ITEMS_SEED:
            conn.execute(
                """
                INSERT INTO disclosure_checklist_items (
                    item_id, category, requirement_title, requirement_description,
                    item_type, applicable_forms, regulatory_reference,
                    requires_judgment, is_active, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    category = excluded.category,
                    requirement_title = excluded.requirement_title,
                    requirement_description = excluded.requirement_description,
                    item_type = excluded.item_type,
                    applicable_forms = excluded.applicable_forms,
                    regulatory_reference = excluded.regulatory_reference,
                    requires_judgment = excluded.requires_judgment,
                    sort_order = excluded.sort_order;
                """,
                (
                    item["item_id"],
                    item["category"],
                    item["requirement_title"],
                    item["requirement_description"],
                    item["item_type"],
                    item["applicable_forms"],
                    item["regulatory_reference"],
                    item["requires_judgment"],
                    item["sort_order"],
                ),
            )


def upsert_checklist_item(
    item_id: str,
    category: str,
    requirement_title: str,
    requirement_description: str,
    item_type: str,
    applicable_forms: str,
    regulatory_reference: str,
    requires_judgment: bool = True,
    is_active: bool = True,
    sort_order: int = 99,
    db_path: Path = DB_PATH,
) -> None:
    """Add or update a configurable checklist item without modifying code."""
    if item_type not in ("Regulatory Requirement", "Analytical Review Suggestion"):
        raise ValueError("item_type must be 'Regulatory Requirement' or 'Analytical Review Suggestion'")
    init_schema(db_path)
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO disclosure_checklist_items (
                item_id, category, requirement_title, requirement_description,
                item_type, applicable_forms, regulatory_reference,
                requires_judgment, is_active, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(item_id) DO UPDATE SET
                category = excluded.category,
                requirement_title = excluded.requirement_title,
                requirement_description = excluded.requirement_description,
                item_type = excluded.item_type,
                applicable_forms = excluded.applicable_forms,
                regulatory_reference = excluded.regulatory_reference,
                requires_judgment = excluded.requires_judgment,
                is_active = excluded.is_active,
                sort_order = excluded.sort_order;
            """,
            (
                item_id.strip(),
                category.strip(),
                requirement_title.strip(),
                requirement_description.strip(),
                item_type,
                applicable_forms.strip(),
                regulatory_reference.strip(),
                1 if requires_judgment else 0,
                1 if is_active else 0,
                int(sort_order),
            ),
        )


def _find_keyword_snippet(text: str, keywords: tuple[str, ...]) -> str | None:
    for ln in text.splitlines():
        s = ln.strip()
        if len(s.split()) < 6:
            continue
        sl = s.lower()
        if any(kw in sl for kw in keywords):
            return s[:650]
    return None


def populate_checklist_evidence(
    db_path: Path = DB_PATH,
    tickers: Iterable[str] | None = None,
    latest_per_form: bool = True,
) -> dict[str, int]:
    """Screen SEC filings and extracted disclosures to link candidate evidence for checklist review.

    Preserves any human-reviewed rows (where reviewed_by != '') rather than overwriting user decisions.
    """
    seed_checklist_items(db_path)
    items = read_table("disclosure_checklist_items", db_path=db_path)
    items = items[items["is_active"] == 1].sort_values("sort_order")
    docs = read_table("filing_documents", db_path=db_path)
    disclosures = read_table("extracted_disclosures", db_path=db_path)

    if docs.empty or items.empty:
        return {"evidence_rows": 0}

    docs = docs[docs["retrieval_status"].isin(["downloaded", "cached"]) & docs["local_path"].notna()].copy()
    if tickers is not None:
        docs = docs[docs["ticker"].isin(set(tickers))]
    if latest_per_form and not docs.empty:
        docs = docs.sort_values("filing_date").groupby(["ticker", "form"], as_index=False).tail(1)

    now_iso = datetime.now(timezone.utc).isoformat()
    evidence_count = 0

    with db_session(db_path) as conn:
        for drow in docs.itertuples(index=False):
            path = Path(str(drow.local_path))
            filing_text = html_to_clean_text(path.read_bytes()) if path.exists() else ""
            sub_disc = disclosures[
                (disclosures["ticker"] == drow.ticker)
                & (disclosures["accession_number"] == drow.accession_number)
            ]

            for item in items.itertuples(index=False):
                # Check applicability to this form (10-K vs 10-Q)
                app_forms = {f.strip() for f in str(item.applicable_forms).split(",")}
                meta = _SEED_META_BY_ID.get(str(item.item_id), {})
                linked_cat = meta.get("linked_category_key")
                kws = meta.get("evidence_keywords", (str(item.category).lower(),))

                if str(drow.form) not in app_forms:
                    status = "Not Applicable"
                    ev_text = f"Checklist item applies to {item.applicable_forms}; filing is {drow.form}."
                    disc_id = None
                else:
                    disc_id = None
                    ev_text = ""
                    if linked_cat and not sub_disc.empty:
                        matched = sub_disc[sub_disc["category_key"] == linked_cat]
                        if not matched.empty:
                            top = matched.sort_values("classification_confidence", ascending=False).iloc[0]
                            disc_id = int(top["disclosure_id"])
                            snippet = _find_keyword_snippet(str(top["raw_text"]), kws) or str(top["raw_text"])[:500]
                            ev_text = f"[{top['note_number']}: {top['note_title']}] {snippet}"

                    if not ev_text and filing_text:
                        snip = _find_keyword_snippet(filing_text, kws)
                        if snip:
                            ev_text = snip

                    if ev_text:
                        # Judgment-heavy items or analytical suggestions stay 'Requires Review' until human sign-off
                        status = "Requires Review" if int(item.requires_judgment) == 1 else "Present"
                    else:
                        # Do not blindly label absent interim items as GAAP 'Missing'—flag for judgment
                        status = "Requires Review" if ("10-Q" in str(drow.form) or int(item.requires_judgment) == 1) else "Missing"
                        ev_text = "No matching passage located automatically; manual filing inspection required."

                # Preserve existing human-reviewed records
                existing = conn.execute(
                    "SELECT reviewed_by FROM disclosure_evidence WHERE item_id = ? AND ticker = ? AND accession_number = ?;",
                    (str(item.item_id), str(drow.ticker), str(drow.accession_number)),
                ).fetchone()
                if existing and str(existing[0] or "").strip():
                    continue

                conn.execute(
                    """
                    INSERT INTO disclosure_evidence (
                        item_id, ticker, accession_number, form, calendar_quarter,
                        status, evidence_text, disclosure_id, filing_url,
                        reviewer_comments, reviewed_by, review_date, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', '', ?)
                    ON CONFLICT(item_id, ticker, accession_number) DO UPDATE SET
                        form = excluded.form,
                        calendar_quarter = excluded.calendar_quarter,
                        status = excluded.status,
                        evidence_text = excluded.evidence_text,
                        disclosure_id = excluded.disclosure_id,
                        filing_url = excluded.filing_url,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        str(item.item_id),
                        str(drow.ticker),
                        str(drow.accession_number),
                        str(drow.form),
                        str(drow.calendar_quarter) if pd.notna(drow.calendar_quarter) else None,
                        status,
                        ev_text,
                        disc_id,
                        str(drow.filing_url),
                        now_iso,
                    ),
                )
                evidence_count += 1

    return {"evidence_rows": evidence_count}


def update_checklist_evidence_status(
    evidence_id: int,
    status: str,
    reviewer_comments: str,
    reviewed_by: str,
    review_progress: str | None = None,
    db_path: Path = DB_PATH,
) -> None:
    """Update automated evidence finding separately from human review progress."""
    valid_statuses = {"Present", "Missing", "Not Applicable", "Requires Review"}
    if status not in valid_statuses:
        raise ValueError(f"Invalid status {status!r}; expected one of {valid_statuses}")
    valid_progress = {"Not Started", "In Progress", "Complete", "Not Applicable"}
    if review_progress is not None and review_progress not in valid_progress:
        raise ValueError(f"Invalid review_progress {review_progress!r}; expected one of {valid_progress}")
    if review_progress == "Complete" and not reviewed_by.strip():
        raise ValueError("Reviewer name is required before marking a checklist item Complete.")
    now_iso = datetime.now(timezone.utc).isoformat()
    review_date = now_iso[:10] if reviewed_by.strip() else ""
    with db_session(db_path) as conn:
        if review_progress is None:
            conn.execute(
                """
                UPDATE disclosure_evidence
                SET status = ?, reviewer_comments = ?, reviewed_by = ?, review_date = ?, updated_at = ?
                WHERE evidence_id = ?;
                """,
                (status, reviewer_comments.strip(), reviewed_by.strip(), review_date, now_iso, evidence_id),
            )
        else:
            conn.execute(
                """
                UPDATE disclosure_evidence
                SET status = ?, review_progress = ?, reviewer_comments = ?, reviewed_by = ?,
                    review_date = ?, updated_at = ?
                WHERE evidence_id = ?;
                """,
                (status, review_progress, reviewer_comments.strip(), reviewed_by.strip(), review_date, now_iso, evidence_id),
            )
