"""Module One: Deterministic SEC 10-K / 10-Q footnote disclosure extraction and classification."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Iterable
import pandas as pd

from src.config import DB_PATH
from src.ingestion.sec_documents import html_to_clean_text
from src.storage.db import db_session, init_schema, read_table


@dataclass(frozen=True)
class CategoryRule:
    """Deterministic classification rule for one accounting disclosure category."""

    category_key: str
    title_patterns: tuple[str, ...]
    body_keywords: tuple[str, ...]
    title_exclude_patterns: tuple[str, ...] = ()


CATEGORY_RULES: tuple[CategoryRule, ...] = (
    CategoryRule(
        category_key="revenue_recognition",
        title_patterns=(
            r"\brevenue\b",
            r"\brevenues\b",
            r"unearned revenue",
            r"deferred revenue",
            r"contract",
        ),
        body_keywords=(
            "revenue recognition",
            "asc 606",
            "performance obligation",
            "remaining performance obligation",
            "transaction price",
            "standalone selling price",
            "deferred revenue",
            "unearned revenue",
            "contract liability",
            "contract liabilities",
            "contract asset",
            "disaggregation of revenue",
            "net sales",
        ),
        title_exclude_patterns=(r"non-operating", r"other income"),
    ),
    CategoryRule(
        category_key="stock_based_compensation",
        title_patterns=(
            r"stock[- ]based compensation",
            r"share[- ]based compensation",
            r"share[- ]based payment",
            r"employee stock",
            r"stock incentive",
            r"equity incentive",
        ),
        body_keywords=(
            "stock-based compensation",
            "share-based compensation",
            "restricted stock",
            "performance stock",
            "stock options",
            "grant-date fair value",
            "unrecognized compensation",
            "employee stock purchase",
            "asc 718",
            "black-scholes",
            "rsus",
        ),
        title_exclude_patterns=(r"stock repurchase", r"treasury stock"),
    ),
    CategoryRule(
        category_key="operating_leases",
        title_patterns=(r"\blease\b", r"\bleases\b"),
        body_keywords=(
            "operating lease",
            "operating leases",
            "finance lease",
            "right-of-use",
            "rou asset",
            "lease liability",
            "lease liabilities",
            "asc 842",
            "weighted-average remaining lease term",
            "weighted-average discount rate",
            "lease cost",
        ),
    ),
    CategoryRule(
        category_key="debt_and_interest",
        title_patterns=(
            r"\bdebt\b",
            r"borrowings",
            r"credit facilit",
            r"senior notes",
            r"commercial paper",
            r"interest expense",
        ),
        body_keywords=(
            "long-term debt",
            "short-term debt",
            "short-term borrowings",
            "commercial paper",
            "senior notes",
            "credit facility",
            "credit facilities",
            "revolving credit",
            "interest expense",
            "maturities of debt",
            "principal amount",
            "effective interest rate",
        ),
        title_exclude_patterns=(r"accumulated other comprehensive", r"fair value"),
    ),
    CategoryRule(
        category_key="income_taxes",
        title_patterns=(r"income tax", r"income taxes", r"taxes on income"),
        body_keywords=(
            "provision for income taxes",
            "effective tax rate",
            "deferred tax asset",
            "deferred tax liabilities",
            "deferred tax",
            "valuation allowance",
            "uncertain tax position",
            "unrecognized tax benefit",
            "asc 740",
            "statutory federal",
            "pillar two",
        ),
        title_exclude_patterns=(r"accumulated other comprehensive", r"other income"),
    ),
    CategoryRule(
        category_key="segment_reporting",
        title_patterns=(r"\bsegment\b", r"\bsegments\b", r"geographic data"),
        body_keywords=(
            "reportable segment",
            "operating segment",
            "segment information",
            "segment reporting",
            "chief operating decision maker",
            "codm",
            "geographic",
            "asc 280",
            "net sales by",
            "segment operating",
        ),
    ),
    CategoryRule(
        category_key="commitments_and_contingencies",
        title_patterns=(
            r"commitments",
            r"contingencies",
            r"legal proceedings",
            r"legal matters",
            r"litigation",
        ),
        body_keywords=(
            "commitments and contingencies",
            "loss contingency",
            "legal proceedings",
            "litigation",
            "unconditional purchase",
            "purchase obligations",
            "indemnification",
            "guarantees",
            "asc 450",
            "reasonably possible",
        ),
    ),
    CategoryRule(
        category_key="earnings_per_share",
        title_patterns=(
            r"earnings per share",
            r"earnings per common share",
            r"net income per share",
            r"net earnings per share",
            r"net earnings per common share",
        ),
        body_keywords=(
            "basic and diluted",
            "diluted earnings per share",
            "diluted net income per share",
            "weighted-average shares",
            "weighted average shares",
            "dilutive",
            "anti-dilutive",
            "antidilutive",
            "asc 260",
        ),
    ),
    CategoryRule(
        category_key="investments_and_fair_value",
        title_patterns=(r"investments?", r"marketable securities", r"fair value", r"financial assets"),
        body_keywords=(
            "fair value measurements", "level 1", "level 2", "level 3", "observable inputs",
            "unobservable inputs", "marketable securities", "available-for-sale", "equity securities",
            "investment securities", "asc 820", "asc 321", "valuation technique",
        ),
        title_exclude_patterns=(r"stock[- ]based",),
    ),
    CategoryRule(
        category_key="credit_losses_and_financial_instruments",
        title_patterns=(r"credit losses?", r"financial instruments", r"accounts receivable", r"receivables"),
        body_keywords=(
            "allowance for credit losses", "expected credit losses", "current expected credit losses",
            "cecl", "asc 326", "credit risk", "trade receivables", "loss allowance",
            "debt securities", "amortized cost basis",
        ),
    ),
)

POLICY_SUBHEADING_MAP: tuple[tuple[str, str], ...] = (
    (r"^revenue recognition$", "revenue_recognition"),
    (r"^revenues?$", "revenue_recognition"),
    (r"^segments?$", "segment_reporting"),
    (r"^segment reporting$", "segment_reporting"),
    (r"^segment information$", "segment_reporting"),
    (r"^stock[- ]based compensation(?: expense)?$", "stock_based_compensation"),
    (r"^share[- ]based compensation(?: expense)?$", "stock_based_compensation"),
    (r"^leases?$", "operating_leases"),
    (r"^income taxes?$", "income_taxes"),
    (r"^earnings per (common )?share$", "earnings_per_share"),
    (r"^net (income|earnings) per (common )?share$", "earnings_per_share"),
    (r"^commitments and contingencies$", "commitments_and_contingencies"),
    (r"^(investments?|marketable securities|fair value|financial instruments)$", "investments_and_fair_value"),
    (r"^(credit losses?|accounts receivable|receivables)$", "credit_losses_and_financial_instruments"),
)

_NOTES_START_RE = re.compile(
    r"^notes\s+to\s+(?:the\s+)?(?:unaudited\s+)?(?:interim\s+)?(?:condensed\s+)?(?:consolidated\s+)?financial\s+statements$",
    re.IGNORECASE,
)
_NOTES_END_10K_RE = re.compile(
    r"^(?:item\s+9\b|signatures\b|report\s+of\s+independent\s+registered)",
    re.IGNORECASE,
)
_NOTES_END_10Q_RE = re.compile(
    r"^(?:item\s+[234]\b[\.\:\s\|]*|management['’]s\s+discussion\s+and\s+analysis)",
    re.IGNORECASE,
)
_NOTE_WORD_RE = re.compile(r"^(?:NOTE|Note)\s+(\d+)\s*[\.\:\-\—\|]?\s*(.*)$")
_NOTE_NUM_RE = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Za-z0-9\s,&/\-\(\)\'\"\’\—]{2,100})$")
_NOTE_NUM_ONLY_RE = re.compile(r"^(\d{1,2})\.$")


def _is_toc_line(line: str) -> bool:
    return bool(re.search(r"\|\s*\d{1,3}$", line.strip()))


def _is_running_header(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if re.fullmatch(r"\d{1,3}", s):
        return True
    if re.match(r"^(table of contents|notes to .*financial statements.*|item\s+\d+[a-z]?)$", s, re.I):
        return True
    if s.startswith("(Dollars in Millions") or s.startswith("(Unaudited)"):
        return True
    if s in ("COLGATE-PALMOLIVE COMPANY", "The Procter & Gamble Company"):
        return True
    return False


def find_notes_line_range(lines: list[str], form: str) -> tuple[int, int] | None:
    """Locate the start and end line indices of the Financial Statement Notes block."""
    start_idx: int | None = None
    for i, ln in enumerate(lines):
        if _NOTES_START_RE.match(ln.strip()) and not _is_toc_line(ln):
            # Confirm a Note 1 heading appears soon after
            window = lines[i + 1 : min(i + 25, len(lines))]
            note_1_lines = [
                w.strip()
                for w in window
                if re.match(r"^(?:NOTE|Note)\s+1\b|^1\.\s*[A-Za-z]?|^1\.$", w.strip())
            ]
            # SEC filing contents pages often repeat the Notes heading and list
            # each note with a page number (for example, "Note 1 ... | 18").
            # Skip that index and continue to the actual statement-note body.
            has_note_1 = bool(note_1_lines) and not all(_is_toc_line(w) for w in note_1_lines)
            if has_note_1:
                start_idx = i + 1
                break

    if start_idx is None:
        return None

    end_idx = len(lines)
    is_10k = "10-K" in form.upper()
    for j in range(start_idx + 10, len(lines)):
        ln = lines[j].strip()
        if _is_toc_line(ln):
            continue
        if is_10k:
            if _NOTES_END_10K_RE.match(ln):
                end_idx = j
                break
        else:
            # In 10-Q, stop at Item 2 MD&A (if Item 1 came first) or Item 3/4
            if re.match(r"^item\s+2[\.\:\s\|]+management", ln, re.I) or re.match(
                r"^management['’]s\s+discussion\s+and\s+analysis\s+of\s+financial\s+condition",
                ln,
                re.I,
            ) or re.match(r"^item\s+[34]\.", ln, re.I):
                end_idx = j
                break
    return start_idx, end_idx


def parse_notes_from_text(clean_text: str, form: str) -> list[dict[str, Any]]:
    """Parse numbered Notes and policy sub-sections from cleaned SEC filing text."""
    lines = clean_text.splitlines()
    bounds = find_notes_line_range(lines, form=form)
    if bounds is None:
        return []
    start_idx, end_idx = bounds
    notes_lines = lines[start_idx:end_idx]

    # Precompute character offsets for each line in clean_text
    line_char_starts: list[int] = []
    pos = 0
    for ln in lines:
        line_char_starts.append(pos)
        pos += len(ln) + 1

    detected: list[dict[str, Any]] = []
    last_note_num = 0
    i = 0
    while i < len(notes_lines):
        ln = notes_lines[i].strip()
        note_num: int | None = None
        note_title: str = ""
        header_end_rel = i

        m_word = _NOTE_WORD_RE.match(ln)
        if m_word:
            cand_num = int(m_word.group(1))
            cand_title = m_word.group(2).strip(" .:-—|")
            if not cand_title and i + 1 < len(notes_lines):
                # Title sits on the next non-header line
                k = i + 1
                while k < len(notes_lines) and _is_running_header(notes_lines[k]):
                    k += 1
                if k < len(notes_lines) and len(notes_lines[k].strip()) <= 120:
                    cand_title = notes_lines[k].strip()
                    header_end_rel = k
            if cand_num >= last_note_num and cand_num <= last_note_num + 5 and cand_title:
                note_num = cand_num
                note_title = cand_title
        else:
            m_num = _NOTE_NUM_RE.match(ln)
            m_only = _NOTE_NUM_ONLY_RE.match(ln)
            if m_num:
                cand_num = int(m_num.group(1))
                cand_title = m_num.group(2).strip()
                if (
                    cand_num == last_note_num + 1 or (last_note_num == 0 and cand_num == 1)
                ) and not cand_title.endswith((".", "%")):
                    note_num = cand_num
                    note_title = cand_title
            elif m_only:
                cand_num = int(m_only.group(1))
                if cand_num == last_note_num + 1 or (last_note_num == 0 and cand_num == 1):
                    k = i + 1
                    while k < len(notes_lines) and _is_running_header(notes_lines[k]):
                        k += 1
                    if k < len(notes_lines) and 3 <= len(notes_lines[k].strip()) <= 110:
                        note_num = cand_num
                        note_title = notes_lines[k].strip()
                        header_end_rel = k

        if note_num is not None:
            last_note_num = note_num
            detected.append(
                {
                    "note_number": f"Note {note_num}",
                    "note_num_int": note_num,
                    "note_title": note_title,
                    "start_rel": i,
                    "body_start_rel": header_end_rel + 1,
                }
            )
            i = header_end_rel + 1
            continue
        i += 1

    if not detected:
        return []

    parsed_notes: list[dict[str, Any]] = []
    for idx, item in enumerate(detected):
        s_rel = item["start_rel"]
        e_rel = detected[idx + 1]["start_rel"] if idx + 1 < len(detected) else len(notes_lines)
        block_lines = [
            ln for ln in notes_lines[s_rel:e_rel] if not _is_running_header(ln)
        ]
        raw_text = "\n".join(block_lines).strip()
        abs_start_line = start_idx + s_rel
        abs_end_line = start_idx + e_rel - 1
        char_start = line_char_starts[abs_start_line]
        char_end = line_char_starts[abs_end_line] + len(lines[abs_end_line])
        parsed_notes.append(
            {
                "note_number": item["note_number"],
                "note_title": item["note_title"],
                "raw_text": raw_text,
                "word_count": len(raw_text.split()),
                "char_start": char_start,
                "char_end": char_end,
                "is_policy_subsection": False,
            }
        )

        # Extract named sub-sections from Accounting Policies / Basis of Presentation notes
        if re.search(r"accounting policies|basis of presentation", item["note_title"], re.I):
            sub_notes = _extract_policy_subsections(
                parent_note_number=item["note_number"],
                parent_note_title=item["note_title"],
                note_lines=notes_lines[item["body_start_rel"] : e_rel],
                base_char_offset=char_start,
            )
            parsed_notes.extend(sub_notes)

    return parsed_notes


def _extract_policy_subsections(
    parent_note_number: str,
    parent_note_title: str,
    note_lines: list[str],
    base_char_offset: int,
) -> list[dict[str, Any]]:
    """Extract policy sub-sections (e.g., Revenue Recognition inside Note 1) cleanly."""
    clean_lines = [ln for ln in note_lines if not _is_running_header(ln)]
    if not clean_lines:
        return []

    heading_indices: list[tuple[int, str, str | None]] = []
    for idx, ln in enumerate(clean_lines):
        stripped = ln.strip()
        if len(stripped) > 75 or stripped.endswith("."):
            continue
        matched_cat: str | None = None
        for pat, cat_key in POLICY_SUBHEADING_MAP:
            if re.match(pat, stripped, re.IGNORECASE):
                matched_cat = cat_key
                break
        # Any short title-case heading terminates a prior policy sub-section
        is_short_heading = (
            matched_cat is not None
            or (
                2 <= len(stripped) <= 60
                and "|" not in stripped
                and not stripped.startswith(("•", "-", "(", "$"))
                and re.match(r"^[A-Z][A-Za-z0-9\s,&/\-\’\']+$", stripped)
                and not any(w in stripped.lower() for w in ("table of contents", "fiscal", "millions"))
                and (idx + 1 < len(clean_lines) and len(clean_lines[idx + 1]) > len(stripped))
            )
        )
        if is_short_heading:
            heading_indices.append((idx, stripped, matched_cat))

    subsections: list[dict[str, Any]] = []
    for k, (h_idx, h_title, cat_key) in enumerate(heading_indices):
        if cat_key is None:
            continue
        end_idx = heading_indices[k + 1][0] if k + 1 < len(heading_indices) else len(clean_lines)
        sub_text = "\n".join(clean_lines[h_idx:end_idx]).strip()
        if len(sub_text.split()) < 20:
            continue
        subsections.append(
            {
                "note_number": f"{parent_note_number} (Policy)",
                "note_title": f"{parent_note_title} — {h_title}",
                "raw_text": sub_text,
                "word_count": len(sub_text.split()),
                "char_start": base_char_offset,
                "char_end": base_char_offset + len(sub_text),
                "is_policy_subsection": True,
                "forced_category_key": cat_key,
            }
        )
    return subsections


def classify_disclosure(
    note_title: str,
    raw_text: str,
    forced_category_key: str | None = None,
) -> list[dict[str, Any]]:
    """Deterministically classify a footnote into one or more accounting categories."""
    if forced_category_key:
        rule = next((r for r in CATEGORY_RULES if r.category_key == forced_category_key), None)
        body_lower = raw_text.lower()
        hits = [kw for kw in (rule.body_keywords if rule else ()) if kw in body_lower]
        return [
            {
                "category_key": forced_category_key,
                "confidence": 0.98,
                "matched_keywords": hits or [note_title.lower()],
                "method": "deterministic_policy_subheading",
            }
        ]

    title_lower = note_title.lower()
    body_lower = raw_text.lower()
    matches: list[dict[str, Any]] = []

    for rule in CATEGORY_RULES:
        if any(re.search(ex, title_lower) for ex in rule.title_exclude_patterns):
            continue
        title_hits = [pat for pat in rule.title_patterns if re.search(pat, title_lower)]
        body_hits = [kw for kw in rule.body_keywords if kw in body_lower]

        if title_hits:
            conf = min(1.0, 0.78 + 0.04 * min(len(body_hits), 5))
            matches.append(
                {
                    "category_key": rule.category_key,
                    "confidence": round(conf, 3),
                    "matched_keywords": body_hits[:10] if body_hits else title_hits,
                    "method": "deterministic_title_and_keywords",
                }
            )
        elif len(body_hits) >= 3 and not re.search(r"accounting policies|basis of presentation", title_lower):
            conf = min(0.85, 0.50 + 0.06 * min(len(body_hits), 5))
            matches.append(
                {
                    "category_key": rule.category_key,
                    "confidence": round(conf, 3),
                    "matched_keywords": body_hits[:10],
                    "method": "deterministic_keyword_density",
                }
            )

    return sorted(matches, key=lambda m: m["confidence"], reverse=True)


def extract_and_store_footnotes(
    db_path: Path = DB_PATH,
    tickers: Iterable[str] | None = None,
    forms: tuple[str, ...] = ("10-K", "10-Q"),
) -> dict[str, int]:
    """Parse cached filing_documents into classified extracted_disclosures rows idempotently."""
    init_schema(db_path)
    docs = read_table("filing_documents", db_path=db_path)
    if docs.empty:
        return {"filings_processed": 0, "notes_parsed": 0, "disclosures_stored": 0, "failures": 0}

    docs = docs[
        docs["retrieval_status"].isin(["downloaded", "cached"])
        & docs["form"].isin(forms)
        & docs["local_path"].notna()
    ].copy()
    if tickers is not None:
        tset = set(tickers)
        docs = docs[docs["ticker"].isin(tset)]

    extracted_at = datetime.now(timezone.utc).isoformat()
    filings_processed = 0
    notes_parsed = 0
    disclosures_stored = 0
    failures = 0

    with db_session(db_path) as conn:
        for row in docs.itertuples(index=False):
            path = Path(str(row.local_path))
            if not path.exists():
                failures += 1
                continue
            try:
                clean_text = html_to_clean_text(path.read_bytes())
                notes = parse_notes_from_text(clean_text, form=str(row.form))
            except Exception as exc:
                failures += 1
                conn.execute(
                    """
                    INSERT INTO ingestion_log (
                        entity_key, dataset, status, source_url, retrieved_at, file_path, record_count, error
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        str(row.ticker),
                        f"footnote_extract_{row.form}",
                        "error",
                        str(row.filing_url),
                        extracted_at,
                        str(path),
                        0,
                        str(exc),
                    ),
                )
                continue

            filings_processed += 1
            notes_parsed += len(notes)
            if not notes:
                failures += 1
                conn.execute(
                    """
                    INSERT INTO ingestion_log (
                        entity_key, dataset, status, source_url, retrieved_at, file_path, record_count, error
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        str(row.ticker),
                        f"footnote_extract_{row.form}",
                        "warning_no_notes",
                        str(row.filing_url),
                        extracted_at,
                        str(path),
                        0,
                        "No numbered footnote headings detected",
                    ),
                )
                continue

            for note in notes:
                classifications = classify_disclosure(
                    note["note_title"],
                    note["raw_text"],
                    forced_category_key=note.get("forced_category_key"),
                )
                for cls in classifications:
                    conn.execute(
                        """
                        INSERT INTO extracted_disclosures (
                            doc_id, ticker, accession_number, form, filing_date,
                            report_date, calendar_quarter, note_number, note_title,
                            category_key, classification_method, classification_confidence,
                            matched_keywords_json, raw_text, word_count, char_start, char_end,
                            filing_url, ai_summary, ai_status, extracted_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 'not_generated', ?)
                        ON CONFLICT(ticker, accession_number, note_title, category_key) DO UPDATE SET
                            doc_id = excluded.doc_id,
                            form = excluded.form,
                            filing_date = excluded.filing_date,
                            report_date = excluded.report_date,
                            calendar_quarter = excluded.calendar_quarter,
                            note_number = excluded.note_number,
                            classification_method = excluded.classification_method,
                            classification_confidence = excluded.classification_confidence,
                            matched_keywords_json = excluded.matched_keywords_json,
                            raw_text = excluded.raw_text,
                            word_count = excluded.word_count,
                            char_start = excluded.char_start,
                            char_end = excluded.char_end,
                            filing_url = excluded.filing_url,
                            extracted_at = excluded.extracted_at;
                        """,
                        (
                            int(row.doc_id),
                            str(row.ticker),
                            str(row.accession_number),
                            str(row.form),
                            str(row.filing_date),
                            str(row.report_date) if pd.notna(row.report_date) else None,
                            str(row.calendar_quarter) if pd.notna(row.calendar_quarter) else None,
                            note["note_number"],
                            note["note_title"],
                            cls["category_key"],
                            cls["method"],
                            cls["confidence"],
                            json.dumps(cls["matched_keywords"]),
                            note["raw_text"],
                            note["word_count"],
                            note["char_start"],
                            note["char_end"],
                            str(row.filing_url),
                            extracted_at,
                        ),
                    )
                    disclosures_stored += 1

    return {
        "filings_processed": filings_processed,
        "notes_parsed": notes_parsed,
        "disclosures_stored": disclosures_stored,
        "failures": failures,
    }


def search_disclosures(
    query: str | None = None,
    tickers: Iterable[str] | None = None,
    category_keys: Iterable[str] | None = None,
    forms: Iterable[str] | None = None,
    calendar_quarters: Iterable[str] | None = None,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """Search and filter extracted SEC footnote disclosures with category metadata."""
    disclosures = read_table("extracted_disclosures", db_path=db_path)
    cats = read_table("disclosure_categories", db_path=db_path)
    if disclosures.empty:
        return disclosures
    if not cats.empty:
        disclosures = disclosures.merge(
            cats[["category_key", "display_name", "asc_topic"]],
            on="category_key",
            how="left",
        )
    if tickers:
        disclosures = disclosures[disclosures["ticker"].isin(set(tickers))]
    if category_keys:
        disclosures = disclosures[disclosures["category_key"].isin(set(category_keys))]
    if forms:
        disclosures = disclosures[disclosures["form"].isin(set(forms))]
    if calendar_quarters:
        disclosures = disclosures[disclosures["calendar_quarter"].isin(set(calendar_quarters))]
    if query and query.strip():
        q = query.strip().lower()
        mask = (
            disclosures["note_title"].str.lower().str.contains(q, na=False, regex=False)
            | disclosures["raw_text"].str.lower().str.contains(q, na=False, regex=False)
        )
        disclosures = disclosures[mask]
    return disclosures.sort_values(["filing_date", "ticker", "note_number"], ascending=[False, True, True]).reset_index(drop=True)
