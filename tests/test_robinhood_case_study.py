"""Regression checks for the accession-specific Robinhood interview case study."""

from src.case_study.robinhood import extract_q3_income_statement, get_fact, load_case_study
from src.config import DB_PATH
from src.storage.db import list_tables, read_table
from src.analytics.screens import tie_out_latest_reported_quarter


def test_case_study_uses_accession_scoped_metrics_and_filing_metadata() -> None:
    case = load_case_study()
    assert case["annual"]["accession_number"] == "0001783879-26-000029"
    assert case["quarter"]["accession_number"] == "0001783879-26-000167"
    assert case["annual_metrics"].iloc[-1]["Net revenue ($m)"] == 4473
    assert case["quarter_metrics"].iloc[1]["Net revenue ($m)"] == 1424
    assert case["quarter_metrics"].iloc[3]["Operating cash flow ($m)"] == 3983


def test_exact_accession_prevents_using_future_restatement() -> None:
    assert get_fact("Revenues", "0001783879-26-000029", "2025-12-31", "2025-01-01") == 4473
    assert get_fact("Revenues", "not-the-filing", "2025-12-31", "2025-01-01") is None


def test_balance_sheet_cash_bridge_and_source_extractions() -> None:
    case = load_case_study()
    assert [check["status"] for check in case["checks"]] == ["PASS", "PASS"]
    assert all(check["variance"] == 0 for check in case["checks"])
    assert len(case["mda"]["10-K/A"].split()) > 5_000
    assert len(case["mda"]["10-Q"].split()) > 5_000
    assert len(case["notes"]["10-K/A"]) >= 10
    assert len(case["notes"]["10-Q"]) >= 10
    for form in ("10-K/A", "10-Q"):
        assert any(n["word_count"] > 500 for n in case["notes"][form])


def test_missing_check_inputs_are_not_a_pass() -> None:
    from src.case_study.robinhood import _check

    assert _check("missing", None, 1.0, "x=y")["status"] == "INSUFFICIENT DATA"


def test_filing_statement_table_and_core_warehouse_remain_separate() -> None:
    statement = extract_q3_income_statement().set_index("Line item")
    assert statement.loc["Transaction-based revenues", "Q3 2026 ($m)"] == 867
    assert statement.loc["Net interest revenues", "Q3 2026 ($m)"] == 415
    assert statement.loc["Other revenues", "Q3 2026 ($m)"] == 142
    assert statement.loc["Total net revenues", "Q3 2026 ($m)"] == 1424
    assert len(list_tables(DB_PATH)) == 43
    assert set(read_table("companies", DB_PATH)["ticker"]) == {"PG", "CL", "KMB", "ADBE", "MSFT", "CRM"}


def test_resume_tie_out_claim_reproduces_nine_zero_variances() -> None:
    standardized = read_table("standardized_financials", DB_PATH)
    raw = read_table("raw_xbrl_facts", DB_PATH)
    for ticker in ("PG", "MSFT", "CRM"):
        result = tie_out_latest_reported_quarter(standardized, raw, ticker)
        assert result["calendar_quarter"].eq("2026Q3").all()
        assert set(result["line_item"]) == {"revenue", "operating_income", "operating_cash_flow"}
        assert result["diff_usd"].eq(0).all()
        assert result["filing_match"].eq("Same filing date and form").all()
