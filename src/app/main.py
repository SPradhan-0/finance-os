"""TickerBell: financial analytics and SEC reporting review for public companies."""

from __future__ import annotations

from pathlib import Path
import sys

# Ensure project root is on sys.path when launched via `streamlit run src/app/main.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from src.app.ui_components import inject_cute_theme
from src.app.views import (
    p01_executive_overview,
    p02_company_explorer,
    p03_financial_statements,
    p04_ratio_analysis,
    p16_data_quality,
    p23_financial_performance,
    p25_app_guide,
    p_forward,
)
from src.storage.db import init_schema


st.set_page_config(
    page_title="TickerBell",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    """Show the focused financial analysis and data-quality views."""
    inject_cute_theme()
    init_schema()

    guide_targets = {
        "Executive Overview": st.Page(p01_executive_overview.render, title="Executive Overview", icon="🏛️", url_path="executive-overview", default=True),
        "Company Explorer": st.Page(p02_company_explorer.render, title="Company Explorer", icon="🔎", url_path="company-explorer"),
        "Financial Statements": st.Page(p03_financial_statements.render, title="Financial Statements", icon="📑", url_path="financial-statements"),
        "Ratios and Benchmarks": st.Page(p04_ratio_analysis.render, title="Ratios and Benchmarks", icon="📐", url_path="ratios"),
        "Data Quality": st.Page(p16_data_quality.render, title="Data Quality & Validation", icon="✅", url_path="data-quality"),
        "Financial Performance": st.Page(p23_financial_performance.render, title="Financial Performance", icon="📊", url_path="financial-performance"),
        "Revenue Forecast": st.Page(p_forward.render, title="Revenue Forecast", icon="📈", url_path="revenue-forecast"),
    }
    guide_page = st.Page(
        lambda: p25_app_guide.render(guide_targets),
        title="App Guide",
        icon="🧭",
        url_path="guide",
    )

    pages = {
        "Start Here": [guide_page],
        "Financial Analytics": [
            guide_targets["Executive Overview"],
            guide_targets["Company Explorer"],
            guide_targets["Financial Statements"],
            guide_targets["Ratios and Benchmarks"],
            guide_targets["Revenue Forecast"],
            guide_targets["Financial Performance"],
        ],
        "Data & Quality": [
            guide_targets["Data Quality"],
        ],
    }

    nav = st.navigation(pages)

    with st.sidebar:
        st.page_link(guide_page, label="App Guide", icon="🧭")

    with st.sidebar:
        st.markdown(
            """
            <div style="
                background: linear-gradient(135deg, #FFFFFF 0%, #EEF5FD 100%);
                border: 1px solid #D7E5F4;
                border-radius: 18px;
                padding: 0.9rem 1rem;
                margin-bottom: 0.75rem;
                box-shadow: 0 4px 14px rgba(63,104,158,0.08);
                text-align: center;
            ">
                <div style="font-family:'Nunito',sans-serif;font-weight:800;font-size:1.15rem;color:#233B5D;margin-top:0.2rem;">
                    TickerBell
                </div>
                <div style="font-size:0.68rem;color:#617792;margin-top:0.35rem;">
                    PG • CL • KMB • ADBE • MSFT • CRM
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    nav.run()


if __name__ == "__main__":
    main()
