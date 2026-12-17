"""Tests for historical actual comparisons and the fictional retail scenario model."""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics.performance import historical_variances
from src.analytics.ratios import compute_financial_ratios
from src.analytics.retail_scenario import RETAIL_BASE, calculate_retail_scenario


def _quarterly() -> pd.DataFrame:
    dates = pd.to_datetime([
        "2023-09-30", "2023-12-31", "2024-03-31", "2024-06-30",
        "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30",
    ])
    revenue = [10, 20, 30, 40, 12, 24, 36, 48]
    return pd.DataFrame({
        "ticker": "TEST", "period_end_date": dates, "fiscal_year_end_month": 6,
        "revenue": revenue, "gross_profit": [v * 0.5 for v in revenue],
        "operating_income": [v * 0.2 for v in revenue], "net_income": [v * 0.1 for v in revenue],
        "operating_cash_flow": [v * 0.15 for v in revenue], "capex": [v * 0.02 for v in revenue],
    })


def test_historical_quarter_and_ytd_variance_follow_fiscal_calendar() -> None:
    q = _quarterly().iloc[:7].copy()
    annual = pd.DataFrame()
    quarterly = historical_variances(q, annual, "TEST", "Quarterly").set_index("metric")
    assert quarterly.loc["Revenue", "current_value"] == 36
    assert quarterly.loc["Revenue", "comparison_value"] == 30
    assert quarterly.loc["Revenue", "variance_pct"] == 20

    ytd = historical_variances(q, annual, "TEST", "Year-to-date").set_index("metric")
    assert ytd.loc["Revenue", "current_value"] == 72
    assert ytd.loc["Revenue", "comparison_value"] == 60
    assert ytd.loc["Free cash flow", "current_value"] == pytest.approx(9.36)
    assert ytd.loc["Revenue", "status"].startswith("Fiscal year-to-date")


def test_incomplete_ytd_is_not_reported_as_comparable() -> None:
    q = _quarterly()
    q = q[~q["period_end_date"].eq(pd.Timestamp("2023-12-31"))]
    result = historical_variances(q, pd.DataFrame(), "TEST", "Year-to-date")
    assert result["status"].str.contains("Incomplete").all()


def test_annual_variance_and_zero_prior_percentage_handling() -> None:
    annual = pd.DataFrame({
        "ticker": ["TEST", "TEST"], "fiscal_year": [2024, 2025],
        "period_end_date": ["2024-06-30", "2025-06-30"],
        "revenue": [0.0, 10.0], "gross_profit": [0.0, 5.0],
        "operating_income": [0.0, 2.0], "net_income": [0.0, 1.0],
        "operating_cash_flow": [0.0, 3.0], "capex": [0.0, 1.0],
    })
    result = historical_variances(pd.DataFrame(), annual, "TEST", "Annual").set_index("metric")
    assert result.loc["Revenue", "variance"] == 10
    assert pd.isna(result.loc["Revenue", "variance_pct"])


def test_retail_scenario_calculations_and_bounds() -> None:
    category, totals = calculate_retail_scenario(RETAIL_BASE, 10, 20, 35, 1.25)
    expected_sales = RETAIL_BASE["base_sales"].sum() * 1.1 * 0.8
    assert totals["net_sales"] == pytest.approx(expected_sales)
    assert totals["gross_profit"] == pytest.approx(expected_sales * 0.65)
    assert totals["operating_income"] == pytest.approx(totals["gross_profit"] - RETAIL_BASE["opex"].sum())
    assert (category["inventory_days"] > 0).all()
    with pytest.raises(ValueError):
        calculate_retail_scenario(RETAIL_BASE, 0, 100, 35, 1)


def test_missing_financial_inputs_are_not_replaced_with_zero_or_assumed_tax() -> None:
    from src.storage.db import read_table

    panel = read_table("panel_dataset")
    ticker = panel["ticker"].iloc[0]
    sample = panel[panel["ticker"].eq(ticker)].sort_values("calendar_quarter").tail(5).copy()
    latest_idx = sample.index[-1]
    sample.loc[latest_idx, ["capex", "depreciation_amortization", "income_tax"]] = float("nan")
    computed = compute_financial_ratios(sample).set_index("calendar_quarter")
    latest_period = sample.loc[latest_idx, "calendar_quarter"]
    assert pd.isna(computed.loc[latest_period, "free_cash_flow"])
    assert pd.isna(computed.loc[latest_period, "ebitda"])
    assert pd.isna(computed.loc[latest_period, "roic_pct"])
