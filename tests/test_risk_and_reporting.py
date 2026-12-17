"""Tests for Monte Carlo risk simulations, anomaly labeling, and Excel workbook formulas."""

from __future__ import annotations

import openpyxl
from pptx import Presentation

from src.config import DB_PATH, OUTPUTS_DIR
from src.storage.db import read_table


def test_monte_carlo_and_stress_scenarios() -> None:
    mc = read_table("risk_monte_carlo_summary", DB_PATH)
    stress = read_table("risk_stress_scenarios", DB_PATH)

    assert len(mc) == 18  # 6 tickers x 3 metrics
    assert (mc["n_simulations"] >= 1000).all()
    assert (mc["p95"] >= mc["p50"]).all()
    assert (mc["p50"] >= mc["p05"]).all()
    assert len(stress) == 72  # 6 tickers x 4 scenarios x 3 metrics


def test_anomaly_detection_non_fraud_labels() -> None:
    anom = read_table("statistical_anomalies", DB_PATH)
    assert not anom.empty
    labels = set(anom["classification_label"].unique())
    assert labels == {"Statistical Outlier (Non-Fraud)", "Within Normal Statistical Range"}
    flagged = anom[anom["is_statistical_outlier"] == 1]
    assert not flagged.empty
    assert (flagged["classification_label"] == "Statistical Outlier (Non-Fraud)").all()


def test_excel_workbook_exists_and_has_live_formulas() -> None:
    xlsx_path = OUTPUTS_DIR / "Finance_OS_Report.xlsx"
    assert xlsx_path.exists()
    wb = openpyxl.load_workbook(xlsx_path, data_only=False)
    expected_sheets = {
        "Executive_Summary",
        "Standardized_Statements",
        "Financial_Ratios",
        "Benchmarking",
        "FPA_Forecasts",
        "Variance_Analysis",
        "Scenario_Sensitivity",
        "Econometrics_Results",
        "Monte_Carlo_Risk",
        "Data_Sources_Audit",
    }
    assert expected_sheets.issubset(set(wb.sheetnames))

    ws_exec = wb["Executive_Summary"]
    formulas_exec = [
        ws_exec.cell(row=r, column=c).value
        for r in range(5, 13)
        for c in range(9, 13)
        if isinstance(ws_exec.cell(row=r, column=c).value, str)
        and ws_exec.cell(row=r, column=c).value.startswith("=")
    ]
    assert len(formulas_exec) >= 20

    ws_bench = wb["Benchmarking"]
    bench_formulas = [
        ws_bench.cell(row=r, column=c).value
        for r in range(5, 15)
        for c in range(3, 10)
        if isinstance(ws_bench.cell(row=r, column=c).value, str)
        and ws_bench.cell(row=r, column=c).value.startswith("=")
    ]
    assert len(bench_formulas) >= 15


def test_pptx_presentation_exists_and_has_slides() -> None:
    pptx_path = OUTPUTS_DIR / "Finance_OS_Presentation.pptx"
    assert pptx_path.exists()
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) >= 8
