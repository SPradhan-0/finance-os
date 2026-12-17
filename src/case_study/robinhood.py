"""Robinhood interview case study sourced from fixed SEC filing accessions."""

from __future__ import annotations

import json
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup

from src.config import PROJECT_ROOT
from src.disclosures.footnotes import parse_notes_from_text
from src.disclosures.mda import extract_mda_from_text
from src.ingestion.sec_documents import html_to_clean_text


CASE_DIR = PROJECT_ROOT / "data" / "case_study" / "robinhood"
MANIFEST_PATH = CASE_DIR / "manifest.json"


def load_manifest() -> list[dict[str, Any]]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def verify_source_files() -> list[str]:
    """Verify the pinned SEC source snapshot against manifest sizes and SHA-256 hashes."""
    problems = []
    for record in load_manifest():
        path = PROJECT_ROOT / record["path"]
        if not path.is_file():
            problems.append(f"Missing source file: {record['path']}")
            continue
        data = path.read_bytes()
        if len(data) != record.get("byte_size"):
            problems.append(f"Unexpected byte size: {record['path']}")
        if hashlib.sha256(data).hexdigest() != record.get("sha256"):
            problems.append(f"SHA-256 mismatch: {record['path']}")
    return problems


def _filing(form: str) -> dict[str, Any]:
    candidates = [r for r in load_manifest() if r.get("form") == form]
    if not candidates:
        raise FileNotFoundError(f"No {form} filing in Robinhood case-study manifest")
    return candidates[0]


@lru_cache(maxsize=1)
def _companyfacts() -> dict[str, Any]:
    return json.loads((CASE_DIR / "companyfacts.json").read_text(encoding="utf-8"))


def get_fact(tag: str, accession: str, end: str, start: str | None = None) -> float | None:
    """Return USD millions for one exact accession and period; never use a later restatement."""
    facts = _companyfacts().get("facts", {}).get("us-gaap", {}).get(tag, {}).get("units", {})
    for unit, rows in facts.items():
        matches = [r for r in rows if r.get("accn") == accession and r.get("end") == end and r.get("start") == start]
        if matches and unit == "USD":
            # CompanyFacts can repeat a concept/unit/period; choose only the exact filed accession.
            return float(matches[-1]["val"]) / 1_000_000
    return None


@lru_cache(maxsize=2)
def _filing_content(form: str) -> tuple[str, str, list[dict[str, Any]]]:
    record = _filing(form)
    path = PROJECT_ROOT / record["path"]
    html = path.read_bytes()
    text = html_to_clean_text(html)
    mda = extract_mda_from_text(text, form)
    notes = parse_notes_from_text(text, form)
    return text, mda["raw_text"] if mda else "", notes


@lru_cache(maxsize=1)
def extract_q3_income_statement() -> pd.DataFrame:
    """Read the four-period income statement table directly from the Q3 filing HTML."""
    record = _filing("10-Q")
    soup = BeautifulSoup((PROJECT_ROOT / record["path"]).read_bytes(), "lxml")
    table = next((t for t in soup.find_all("table") if "Transaction-based revenues" in t.get_text(" ", strip=True) and "Three Months Ended September 30" in t.get_text(" ", strip=True)), None)
    if table is None:
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    keep_labels = {
        "transaction-based revenues", "net interest revenues", "other revenues", "total net revenues",
        "brokerage and transaction", "technology and development", "operations", "provision for credit losses",
        "marketing", "general and administrative", "total operating expenses", "other income (expense), net",
        "income before income taxes", "provision for income taxes", "net income", "net income attributable to robinhood",
    }
    for tr in table.find_all("tr"):
        cells = [cell.get_text(" ", strip=True).replace("\xa0", " ") for cell in tr.find_all(["td", "th"], recursive=False)]
        if len(cells) < 2:
            continue
        label = " ".join(cells[0].split()).rstrip(":")
        if not label or label.lower() not in keep_labels:
            continue
        numbers = []
        for cell in cells[1:]:
            cleaned = cell.strip().replace("$", "").replace(",", "").replace(" ", "")
            if cleaned in {"—", "–", "-", ""}:
                continue
            try:
                numbers.append(-float(cleaned[1:-1]) if cleaned.startswith("(") and cleaned.endswith(")") else float(cleaned))
            except ValueError:
                continue
        if len(numbers) == 4:
            rows.append({"Line item": label, "Q3 2025 ($m)": numbers[0], "Q3 2026 ($m)": numbers[1], "9M 2025 ($m)": numbers[2], "9M 2026 ($m)": numbers[3]})
    return pd.DataFrame(rows)


def load_case_study() -> dict[str, Any]:
    """Build traceable metrics, financial checks, and source text from the local SEC snapshot."""
    source_problems = verify_source_files()
    if source_problems:
        raise ValueError("SEC snapshot verification failed: " + "; ".join(source_problems))
    annual = _filing("10-K/A")
    quarter = _filing("10-Q")
    annual_accession, quarter_accession = annual["accession_number"], quarter["accession_number"]
    annual_end, quarter_end = annual["report_period"], quarter["report_period"]

    annual_rows = []
    for year in (2023, 2024, 2025):
        end = f"{year}-12-31"
        annual_rows.append({
            "Period": f"FY{year}",
            "Net revenue ($m)": get_fact("Revenues", annual_accession, end, f"{year}-01-01"),
            "Operating expenses ($m)": get_fact("OperatingExpenses", annual_accession, end, f"{year}-01-01"),
            "Net income ($m)": get_fact("NetIncomeLoss", annual_accession, end, f"{year}-01-01"),
            "Operating cash flow ($m)": get_fact("NetCashProvidedByUsedInOperatingActivities", annual_accession, end, f"{year}-01-01"),
            "Share-based compensation ($m)": get_fact("ShareBasedCompensation", annual_accession, end, f"{year}-01-01"),
        })

    qrows = []
    for label, start, end in (
        ("Q3 2025", "2025-07-01", "2025-09-30"),
        ("Q3 2026", "2026-07-01", "2026-09-30"),
        ("9M 2025", "2025-01-01", "2025-09-30"),
        ("9M 2026", "2026-01-01", "2026-09-30"),
    ):
        qrows.append({
            "Period": label,
            "Net revenue ($m)": get_fact("Revenues", quarter_accession, end, start),
            "Operating expenses ($m)": get_fact("OperatingExpenses", quarter_accession, end, start),
            "Net income attributable to common stockholders ($m)": get_fact("NetIncomeLossAvailableToCommonStockholdersBasic", quarter_accession, end, start),
            "Operating cash flow ($m)": get_fact("NetCashProvidedByUsedInOperatingActivities", quarter_accession, end, start),
            "Share-based compensation ($m)": get_fact(
                "AllocatedShareBasedCompensationExpense" if start[5:7] == "07" else "ShareBasedCompensation",
                quarter_accession, end, start,
            ),
        })

    q3 = qrows[1]
    assets = get_fact("Assets", quarter_accession, quarter_end)
    liabilities = get_fact("Liabilities", quarter_accession, quarter_end)
    equity = get_fact("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", quarter_accession, quarter_end)
    check_bs = _check("Balance sheet equation", assets, liabilities + equity if liabilities is not None and equity is not None else None, "Assets = liabilities + equity")

    cfo = get_fact("NetCashProvidedByUsedInOperatingActivities", quarter_accession, "2026-09-30", "2026-01-01")
    cfi = get_fact("NetCashProvidedByUsedInInvestingActivities", quarter_accession, "2026-09-30", "2026-01-01")
    cff = get_fact("NetCashProvidedByUsedInFinancingActivities", quarter_accession, "2026-09-30", "2026-01-01")
    fx = get_fact("EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", quarter_accession, "2026-09-30", "2026-01-01")
    beginning = get_fact("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", quarter_accession, "2025-12-31")
    ending = get_fact("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", quarter_accession, "2026-09-30")
    cash_change = sum(v for v in (cfo, cfi, cff, fx) if v is not None) if all(v is not None for v in (cfo, cfi, cff, fx)) else None
    check_cash = _check("Cash flow reconciliation", ending - beginning if beginning is not None and ending is not None else None, cash_change, "Ending cash less beginning cash = CFO + CFI + CFF + FX")

    annual_text, annual_mda, annual_notes = _filing_content("10-K/A")
    q_text, q_mda, q_notes = _filing_content("10-Q")
    return {
        "annual": annual, "quarter": quarter,
        "source_verification": "PASS",
        "annual_metrics": pd.DataFrame(annual_rows), "quarter_metrics": pd.DataFrame(qrows),
        "q3_income_statement": extract_q3_income_statement(),
        "checks": [check_bs, check_cash],
        "balance_sheet": {"assets": assets, "liabilities": liabilities, "equity": equity},
        "cash_bridge": {"beginning": beginning, "cfo": cfo, "cfi": cfi, "cff": cff, "fx": fx, "ending": ending},
        "mda": {"10-K/A": annual_mda, "10-Q": q_mda},
        "notes": {"10-K/A": annual_notes, "10-Q": q_notes},
        "texts": {"10-K/A": annual_text, "10-Q": q_text},
    }


def _check(name: str, expected: float | None, actual: float | None, calculation: str, tolerance: float = 1.0) -> dict[str, Any]:
    if expected is None or actual is None:
        status, variance = "INSUFFICIENT DATA", None
    else:
        variance = expected - actual
        status = "PASS" if abs(variance) <= tolerance else "FAIL"
    return {"name": name, "expected": expected, "actual": actual, "variance": variance, "tolerance": tolerance, "status": status, "calculation": calculation}
