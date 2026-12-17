"""Headless Streamlit AppTest verification across the application pages."""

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
    "src.app.views.p23_financial_performance",
    "src.app.views.p24_retail_finance",
    "src.app.views.p25_app_guide",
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


def test_financial_performance_company_period_and_metric_filters() -> None:
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(PROJECT_ROOT)!r})\n"
        "from src.app.views.p23_financial_performance import render\n"
        "render()\n"
    )
    at = AppTest.from_string(script, default_timeout=30).run()
    at.radio[0].set_value("Annual")
    at.multiselect[0].set_value(["PG", "MSFT"])
    at.selectbox[0].set_value("revenue_yoy_pct")
    at.run()
    assert not at.exception, f"Financial performance filters raised exception: {at.exception}"


def test_guide_page_links_to_navigation_page() -> None:
    script = (
        "import sys, streamlit as st\n"
        f"sys.path.insert(0, {str(PROJECT_ROOT)!r})\n"
        "from src.app.views.p25_app_guide import render\n"
        "performance = st.Page(lambda: st.write('performance'), title='Financial Performance', url_path='financial-performance')\n"
        "guide = st.Page(lambda: render({'Financial Performance': performance}), title='App Guide', url_path='guide', default=True)\n"
        "st.navigation([guide, performance]).run()\n"
    )
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception, f"Guide page link raised exception: {at.exception}"


@pytest.mark.parametrize(
    "module_path",
    ["src.app.views.p19_internal_controls", "src.app.views.p20_disclosure_checklist"],
)
def test_read_only_demo_hides_review_writes(module_path: str, monkeypatch) -> None:
    monkeypatch.setenv("TICKERBELL_READ_ONLY", "true")
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(PROJECT_ROOT)!r})\n"
        f"from {module_path} import render\n"
        "render()\n"
    )
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception, f"Read-only page {module_path} raised exception: {at.exception}"
    visible_buttons = {button.label for button in at.button}
    assert "Run All Automated Controls Now" not in visible_buttons
    assert not {"Save Exception Update", "Submit Review Decision", "Save Checklist Review"} & visible_buttons
