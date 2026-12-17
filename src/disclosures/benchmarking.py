"""Module Five: Peer disclosure benchmarking across companies and reporting periods."""

from __future__ import annotations

from datetime import datetime, timezone
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
from typing import Any, Iterable
import pandas as pd

from src.config import DB_PATH
from src.storage.db import db_session, init_schema, read_table


TOPIC_CONCEPT_PHRASES: dict[str, tuple[str, ...]] = {
    "revenue_recognition": (
        "performance obligation",
        "remaining performance obligation",
        "point in time",
        "over time",
        "standalone selling price",
        "transaction price",
        "variable consideration",
        "deferred revenue",
        "unearned revenue",
        "contract liability",
        "contract asset",
        "sales returns",
        "trade promotions",
        "capitalized",
        "disaggregation",
    ),
    "stock_based_compensation": (
        "restricted stock units",
        "performance stock units",
        "stock options",
        "employee stock purchase",
        "grant-date fair value",
        "black-scholes",
        "monte carlo",
        "forfeiture",
        "unrecognized compensation",
        "vesting",
    ),
    "operating_leases": (
        "right-of-use",
        "operating lease",
        "finance lease",
        "weighted-average remaining lease term",
        "weighted-average discount rate",
        "incremental borrowing rate",
        "short-term lease",
        "variable lease",
        "maturity",
    ),
    "debt_and_interest": (
        "senior notes",
        "commercial paper",
        "revolving credit",
        "credit facility",
        "maturities",
        "covenant",
        "interest rate swap",
        "effective interest rate",
        "unamortized",
        "fair value",
    ),
    "income_taxes": (
        "effective tax rate",
        "statutory",
        "deferred tax asset",
        "deferred tax liabilities",
        "valuation allowance",
        "uncertain tax position",
        "unrecognized tax benefit",
        "foreign tax",
        "pillar two",
        "gilti",
        "research and development",
    ),
    "segment_reporting": (
        "chief operating decision maker",
        "codm",
        "reportable segment",
        "operating segment",
        "geographic",
        "significant segment expenses",
        "corporate",
        "intersegment",
    ),
    "commitments_and_contingencies": (
        "purchase obligations",
        "unconditional purchase",
        "legal proceedings",
        "litigation",
        "reasonably possible",
        "probable",
        "indemnification",
        "guarantees",
        "loss contingency",
    ),
    "earnings_per_share": (
        "basic",
        "diluted",
        "weighted-average shares",
        "treasury stock method",
        "anti-dilutive",
        "antidilutive",
        "restricted stock",
        "stock options",
    ),
    "investments_and_fair_value": (
        "marketable securities", "available-for-sale", "equity securities", "amortized cost",
        "fair value", "level 1", "level 2", "level 3", "valuation technique", "observable inputs",
    ),
    "credit_losses_and_financial_instruments": (
        "allowance for credit losses", "expected credit losses", "cecl", "trade receivables",
        "credit risk", "debt securities", "loss allowance", "amortized cost basis",
    ),
}

TOPIC_TIMING_KEYWORDS: dict[str, tuple[str, ...]] = {
    "revenue_recognition": ("recognized", "over time", "point in time", "upon delivery", "upon transfer", "subscription", "performance obligation"),
    "stock_based_compensation": ("vest", "vesting", "grant date", "recognized over", "weighted-average", "remaining"),
    "operating_leases": ("lease term", "discount rate", "years", "maturities", "straight-line"),
    "debt_and_interest": ("maturity", "maturities", "due ", "interest rate", "credit facility", "commercial paper"),
    "income_taxes": ("effective tax rate", "statutory", "valuation allowance", "unrecognized tax"),
    "segment_reporting": ("codm", "chief operating decision maker", "reportable segment", "one operating segment", "revenues by"),
    "commitments_and_contingencies": ("commitments", "obligations", "legal", "litigation", "reasonably possible", "material"),
    "earnings_per_share": ("basic", "diluted", "weighted-average", "excluded", "anti-dilutive", "antidilutive"),
    "investments_and_fair_value": ("maturity", "available-for-sale", "fair value", "level 1", "level 2", "level 3", "valuation"),
    "credit_losses_and_financial_instruments": ("allowance", "expected credit loss", "credit risk", "amortized cost", "receivable"),
}

CATEGORY_TO_ANNUAL_METRIC: dict[str, tuple[str, str]] = {
    "revenue_recognition": ("revenue", "Annual Revenue"),
    "stock_based_compensation": ("stock_based_compensation", "Annual SBC Expense"),
    "debt_and_interest": ("long_term_debt", "Long-Term Debt"),
    "income_taxes": ("income_tax", "Annual Income Tax"),
    "earnings_per_share": ("eps_diluted", "Diluted EPS"),
}


def _split_sentences(text: str) -> list[str]:
    """Extract clean narrative sentences while ignoring dense pipe-delimited table rows."""
    narrative_lines = [
        ln.strip() for ln in text.splitlines() if ln.strip() and ln.count("|") < 3 and len(ln.split()) >= 6
    ]
    joined = " ".join(narrative_lines)
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z])", joined)
    return [s.strip() for s in sents if len(s.split()) >= 7]


def _extract_policy_summary(text: str, max_sentences: int = 3) -> str:
    sents = _split_sentences(text)
    if not sents:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()][:5]
        return " ".join(lines)[:600]
    return " ".join(sents[:max_sentences])[:750]


def _extract_timing_or_terms(text: str, category_key: str) -> str:
    sents = _split_sentences(text)
    kws = TOPIC_TIMING_KEYWORDS.get(category_key, ())
    scored: list[tuple[int, str]] = []
    for s in sents:
        sl = s.lower()
        hits = sum(1 for kw in kws if kw in sl)
        if hits > 0:
            scored.append((hits, s))
    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return "No explicit timing/term sentence isolated; inspect full disclosure text."
    return " ".join(s for _, s in scored[:2])[:750]


def _extract_quantitative_highlights(
    text: str,
    category_key: str,
    ticker: str,
    report_date: str | None,
    std_a: pd.DataFrame,
) -> dict[str, Any]:
    """Extract dollar, percentage, and term figures deterministically + DB metric context."""
    dollars = re.findall(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|thousand))?", text, re.I)
    percents = re.findall(r"\b\d+(?:\.\d+)?\s*%", text)
    years = re.findall(r"\b\d+(?:\.\d+)?\s+years?\b", text, re.I)

    highlights: dict[str, Any] = {
        "dollar_mentions": list(dict.fromkeys(d.strip() for d in dollars))[:6],
        "percent_mentions": list(dict.fromkeys(p.strip() for p in percents))[:6],
        "duration_mentions": list(dict.fromkeys(y.strip() for y in years))[:4],
    }

    if category_key in CATEGORY_TO_ANNUAL_METRIC and not std_a.empty:
        col, label = CATEGORY_TO_ANNUAL_METRIC[category_key]
        sub = std_a[std_a["ticker"] == ticker].sort_values("period_end_date")
        if not sub.empty and col in sub.columns:
            match = sub
            if report_date:
                m = sub[sub["period_end_date"].astype(str).str.slice(0, 4) == str(report_date)[:4]]
                if not m.empty:
                    match = m
            val = match.iloc[-1][col]
            if pd.notna(val):
                highlights["db_metric_label"] = label
                highlights["db_metric_value"] = float(val)
    return highlights


def _compute_yoy_change(current_text: str, prior_text: str | None) -> tuple[float | None, str]:
    """Compare disclosure language across reporting periods using SequenceMatcher."""
    if not prior_text:
        return None, "No prior same-form filing available in local archive for period diff."
    cur_norm = re.sub(r"\s+", " ", current_text).strip()
    prev_norm = re.sub(r"\s+", " ", prior_text).strip()
    # Cap length for fast deterministic SequenceMatcher runtime
    sim = SequenceMatcher(None, prev_norm[:15000], cur_norm[:15000]).ratio()

    cur_sents = set(_split_sentences(current_text))
    prev_sents = set(_split_sentences(prior_text))
    added = [s for s in _split_sentences(current_text) if s not in prev_sents]
    removed = [s for s in _split_sentences(prior_text) if s not in cur_sents]

    if sim >= 0.96 and not added:
        summary = f"Substantially unchanged ({sim:.1%} text similarity vs prior period)."
    else:
        sample_added = added[0][:220] if added else "Numeric tables or phrasing updated."
        summary = (
            f"Similarity {sim:.1%}; {len(added)} added/updated sentence(s), "
            f"{len(removed)} removed/revised. Example update: {sample_added}"
        )
    return round(sim, 4), summary


def build_peer_disclosure_benchmarks(
    db_path: Path = DB_PATH,
    forms: tuple[str, ...] = ("10-K", "10-Q"),
) -> dict[str, int]:
    """Generate and persist normalized peer_disclosure_comparisons from extracted_disclosures."""
    init_schema(db_path)
    disclosures = read_table("extracted_disclosures", db_path=db_path)
    if disclosures.empty:
        return {"comparisons_stored": 0}

    disclosures = disclosures[disclosures["form"].isin(forms)].copy()
    std_a = read_table("annual_financials", db_path=db_path)
    now_iso = datetime.now(timezone.utc).isoformat()

    # Combine multiple extracted notes for the same (category_key, ticker, accession_number)
    grouped_records: list[dict[str, Any]] = []
    for (cat_key, ticker, accn), grp in disclosures.groupby(
        ["category_key", "ticker", "accession_number"], sort=True
    ):
        grp = grp.sort_values("note_number")
        head = grp.iloc[0]
        combined_text = "\n\n".join(
            f"[{r.note_number}: {r.note_title}]\n{r.raw_text}"
            for r in grp.itertuples(index=False)
        )
        grouped_records.append(
            {
                "category_key": str(cat_key),
                "ticker": str(ticker),
                "accession_number": str(accn),
                "form": str(head["form"]),
                "filing_date": str(head["filing_date"]),
                "report_date": str(head["report_date"]) if pd.notna(head["report_date"]) else None,
                "calendar_quarter": str(head["calendar_quarter"]) if pd.notna(head["calendar_quarter"]) else None,
                "filing_url": str(head["filing_url"]),
                "combined_text": combined_text,
            }
        )

    gdf = pd.DataFrame(grouped_records).sort_values(
        ["category_key", "ticker", "form", "filing_date"],
        ascending=[True, True, True, True],
    )

    stored = 0
    with db_session(db_path) as conn:
        for (cat_key, ticker, form), grp in gdf.groupby(["category_key", "ticker", "form"], sort=False):
            prev_text: str | None = None
            for row in grp.itertuples(index=False):
                text = row.combined_text
                lower = text.lower()
                phrases = [
                    p for p in TOPIC_CONCEPT_PHRASES.get(cat_key, ()) if p in lower
                ]
                policy_summary = _extract_policy_summary(text)
                timing_or_terms = _extract_timing_or_terms(text, cat_key)
                quant = _extract_quantitative_highlights(
                    text, cat_key, ticker, row.report_date, std_a
                )
                sim, change_summary = _compute_yoy_change(text, prev_text)
                prev_text = text

                conn.execute(
                    """
                    INSERT INTO peer_disclosure_comparisons (
                        category_key, ticker, accession_number, form, filing_date,
                        calendar_quarter, filing_url, policy_summary, timing_or_terms,
                        quantitative_highlights_json, key_phrases_json,
                        yoy_language_similarity, yoy_change_summary, excerpt_text, generated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(category_key, ticker, accession_number) DO UPDATE SET
                        form = excluded.form,
                        filing_date = excluded.filing_date,
                        calendar_quarter = excluded.calendar_quarter,
                        filing_url = excluded.filing_url,
                        policy_summary = excluded.policy_summary,
                        timing_or_terms = excluded.timing_or_terms,
                        quantitative_highlights_json = excluded.quantitative_highlights_json,
                        key_phrases_json = excluded.key_phrases_json,
                        yoy_language_similarity = excluded.yoy_language_similarity,
                        yoy_change_summary = excluded.yoy_change_summary,
                        excerpt_text = excluded.excerpt_text,
                        generated_at = excluded.generated_at;
                    """,
                    (
                        cat_key,
                        ticker,
                        row.accession_number,
                        form,
                        row.filing_date,
                        row.calendar_quarter,
                        row.filing_url,
                        policy_summary,
                        timing_or_terms,
                        json.dumps(quant),
                        json.dumps(phrases),
                        sim,
                        change_summary,
                        text[:12000],
                        now_iso,
                    ),
                )
                stored += 1

    return {"comparisons_stored": stored}


def compare_peers_on_topic(
    category_key: str,
    tickers: Iterable[str] | None = None,
    form: str = "10-K",
    latest_only: bool = True,
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    """Compare peer companies on one accounting topic with similarity and review flags."""
    df = read_table("peer_disclosure_comparisons", db_path=db_path)
    companies = read_table("companies", db_path=db_path)
    if df.empty:
        return {
            "peer_table": pd.DataFrame(),
            "similarity_matrix": pd.DataFrame(),
            "common_themes": [],
            "unique_or_missing_notes": [],
            "disclaimer": "Disclosure differences reflect business models and materiality, not noncompliance.",
        }

    sub = df[(df["category_key"] == category_key) & (df["form"] == form)].copy()
    all_tickers = sorted(companies["ticker"].tolist()) if not companies.empty else sorted(df["ticker"].unique().tolist())
    target_tickers = sorted(set(tickers)) if tickers else all_tickers
    sub = sub[sub["ticker"].isin(target_tickers)]

    if latest_only and not sub.empty:
        sub = sub.sort_values("filing_date").groupby("ticker", as_index=False).tail(1)
    sub = sub.sort_values(["ticker", "filing_date"], ascending=[True, False]).reset_index(drop=True)

    # Identify missing peers for manual review
    present_tickers = set(sub["ticker"].tolist())
    missing_tickers = [t for t in target_tickers if t not in present_tickers]

    # Analyze common vs peer-specific accounting phrases
    phrase_counts: dict[str, list[str]] = {}
    for r in sub.itertuples(index=False):
        try:
            phrases = json.loads(r.key_phrases_json)
        except Exception:
            phrases = []
        for p in phrases:
            phrase_counts.setdefault(p, [])
            if r.ticker not in phrase_counts[p]:
                phrase_counts[p].append(r.ticker)

    n_peers = max(len(present_tickers), 1)
    common_themes = [p for p, ts in sorted(phrase_counts.items()) if len(ts) >= max(2, (n_peers + 1) // 2)]
    diff_notes: list[str] = []
    for mt in missing_tickers:
        diff_notes.append(f"{mt}: No extracted {form} disclosure for {category_key} — verify whether immaterial or disclosed under another caption.")
    for p, ts in sorted(phrase_counts.items()):
        if len(ts) == 1 and n_peers >= 2:
            diff_notes.append(f"Concept '{p}' appears only in {ts[0]} among compared peers.")

    # Pairwise concept-set Jaccard similarity matrix across latest filing per peer
    latest_rows = sub.sort_values("filing_date").groupby("ticker", as_index=False).tail(1)
    peer_phrases: dict[str, set[str]] = {}
    for r in latest_rows.itertuples(index=False):
        try:
            peer_phrases[r.ticker] = set(json.loads(r.key_phrases_json))
        except Exception:
            peer_phrases[r.ticker] = set()

    tickers_list = sorted(peer_phrases.keys())
    sim_rows: list[dict[str, Any]] = []
    for t1 in tickers_list:
        row_d: dict[str, Any] = {"ticker": t1}
        s1 = peer_phrases[t1]
        for t2 in tickers_list:
            s2 = peer_phrases[t2]
            union = s1 | s2
            row_d[t2] = round(len(s1 & s2) / len(union), 3) if union else 0.0
        sim_rows.append(row_d)
    sim_matrix = pd.DataFrame(sim_rows).set_index("ticker") if sim_rows else pd.DataFrame()

    return {
        "peer_table": sub,
        "similarity_matrix": sim_matrix,
        "common_themes": common_themes,
        "unique_or_missing_notes": diff_notes,
        "disclaimer": (
            "Differences in disclosure language or detail do not indicate GAAP/SEC noncompliance. "
            "Companies operate different business models (consumer staples vs. enterprise software) "
            "and apply materiality judgments accordingly."
        ),
    }
