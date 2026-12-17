"""Headless Streamlit AppTest verification across all 16 application pages."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from src.config import PROJECT_ROOT


PAGE_MODULES = [
    "src.app.views.p01_executive_overview",
    "src.app.views.p02_company_explorer",
    "src.app.views.p03_financial_statements",
    "src.app.views.p04_ratio_analysis",
    "src.app.views.p05_company_benchmarking",
    "src.app.views.p06_fpa_variance",
    "src.app.views.p07_revenue_forecasting",
    "src.app.views.p08_expense_forecasting",
    "src.app.views.p09_cashflow_forecasting",
    "src.app.views.p10_macroeconomic_analysis",
    "src.app.views.p11_econometric_research",
    "src.app.views.p12_risk_monte_carlo",
    "src.app.views.p13_anomaly_detection",
    "src.app.views.p14_scenario_analysis",
    "src.app.views.p15_automated_reports",
    "src.app.views.p16_data_quality",
    "src.app.views.p17_sec_footnotes",
    "src.app.views.p18_mda_analysis",
    "src.app.views.p19_internal_controls",
    "src.app.views.p20_disclosure_checklist",
    "src.app.views.p21_peer_disclosures",
    "src.app.views.p22_robinhood_case_study",
]


@pytest.mark.parametrize("module_path", PAGE_MODULES)
def test_streamlit_page_renders_without_exception(module_path: str) -> None:
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(PROJECT_ROOT)!r})\n"
        f"from {module_path} import render\n"
        "render()\n"
    )
    at = AppTest.from_string(script, default_timeout=30)
    at.run()
    assert not at.exception, f"Page {module_path} raised exception: {at.exception}"


def test_main_navigation_entrypoint() -> None:
    at = AppTest.from_file(str(PROJECT_ROOT / "src" / "app" / "main.py"), default_timeout=30)
    at.run()
    assert not at.exception, f"Main app raised exception: {at.exception}"
