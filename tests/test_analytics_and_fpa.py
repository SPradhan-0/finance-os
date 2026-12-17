"""Tests for financial statement analytics, DuPont identity, GAAP checks, and FP&A separation."""

from __future__ import annotations

import pandas as pd
from src.analytics.statements import validate_gaap_identities
from src.analytics.ratios import compute_financial_ratios

from src.config import DB_PATH
from src.storage.db import read_table


def test_financial_ratios_and_dupont_identity() -> None:
    ratios = read_table("financial_ratios", DB_PATH)
    assert not ratios.empty
    valid_dp = ratios.dropna(subset=["dupont_identity_err_pct"])
    assert not valid_dp.empty
    assert (valid_dp["dupont_identity_err_pct"] < 1e-3).all()

    # Verify FCF = OCF - CapEx
    valid_cf = ratios.dropna(subset=["operating_cash_flow", "capex", "free_cash_flow"])
    diff = (valid_cf["free_cash_flow"] - (valid_cf["operating_cash_flow"] - valid_cf["capex"])).abs()
    assert (diff < 1e-2).all()


def test_dupont_missing_inputs_are_insufficient_not_pass() -> None:
    panel = read_table("panel_dataset", DB_PATH)
    recomputed = compute_financial_ratios(panel)
    status = recomputed["dupont_check_status"]
    assert int(status.eq("PASS").sum()) == 294
    assert int(status.eq("INSUFFICIENT DATA").sum()) == 36
    assert int(status.eq("FAIL").sum()) == 0
    assert recomputed.loc[status.eq("INSUFFICIENT DATA"), "dupont_reconciled"].isna().all()


def test_gaap_reconciliation_checks() -> None:
    checks = read_table("gaap_reconciliation_checks", DB_PATH)
    assert not checks.empty
    assert checks["gp_valid"].mean() >= 0.98


def test_gaap_identity_checks_do_not_pass_when_source_values_are_missing() -> None:
    sample = pd.DataFrame(
        [{
            "ticker": "TEST",
            "calendar_quarter": "2025Q1",
            "period_end_date": "2025-03-31",
            "revenue": 100.0,
            "cost_of_revenue": None,
            "gross_profit": 70.0,
            "total_assets": 200.0,
            "total_liabilities": None,
            "stockholders_equity": 80.0,
            "operating_cash_flow": None,
            "capex": 10.0,
        }]
    )
    result = validate_gaap_identities(sample).iloc[0]
    assert not bool(result["gp_evaluable"])
    assert not bool(result["gp_valid"])
    assert not bool(result["bs_evaluable"])
    assert not bool(result["bs_valid"])
    assert not bool(result["fcf_evaluable"])


def test_fpa_separates_actuals_from_simulated_assumptions() -> None:
    rolling = read_table("fpa_rolling_forecasts", DB_PATH)
    assert not rolling.empty
    actuals = rolling[rolling["record_type"] == "historical_actual"]
    forecasts = rolling[rolling["record_type"] == "rolling_forecast"]
    assert (actuals["is_simulated"] == 0).all()
    assert (forecasts["is_simulated"] == 1).all()
    assert set(forecasts["scenario"].unique()) == {"Base", "Bull", "Bear"}

    variances = read_table("fpa_budget_variances", DB_PATH)
    assert not variances.empty
    assert (variances["is_simulated_budget"] == 1).all()
