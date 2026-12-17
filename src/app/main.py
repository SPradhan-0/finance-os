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
    p17_sec_footnotes,
    p18_mda_analysis,
    p19_internal_controls,
    p20_disclosure_checklist,
    p21_peer_disclosures,
    p22_robinhood_case_study,
    p23_financial_performance,
    p24_retail_finance,
    p25_app_guide,
    p_forward,
    p_study,
)
from src.disclosures.ai_assistant import get_ai_config
from src.storage.db import init_schema


st.set_page_config(
    page_title="TickerBell",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    """Show the core analytics views alongside the SEC reporting and control modules."""
    inject_cute_theme()
    init_schema()

    guide_targets = {
        "Executive Overview": st.Page(p01_executive_overview.render, title="Executive Overview", icon="🏛️", url_path="executive-overview", default=True),
        "Company Explorer": st.Page(p02_company_explorer.render, title="Company Explorer", icon="🔎", url_path="company-explorer"),
        "Financial Statements": st.Page(p03_financial_statements.render, title="Financial Statements", icon="📑", url_path="financial-statements"),
        "Ratios and Benchmarks": st.Page(p04_ratio_analysis.render, title="Ratios and Benchmarks", icon="📐", url_path="ratios"),
        "SEC Footnote Disclosures": st.Page(p17_sec_footnotes.render, title="SEC Footnote Disclosures", icon="📜", url_path="sec-footnotes"),
        "MD&A Analysis": st.Page(p18_mda_analysis.render, title="MD&A Analysis", icon="📝", url_path="mda-analysis"),
        "Internal Controls & Tie-Outs": st.Page(p19_internal_controls.render, title="Internal Controls & Tie-Outs", icon="🛡️", url_path="internal-controls"),
        "GAAP / SEC Disclosure Checklist": st.Page(p20_disclosure_checklist.render, title="GAAP / SEC Disclosure Checklist", icon="☑️", url_path="disclosure-checklist"),
        "Peer Disclosure Benchmarking": st.Page(p21_peer_disclosures.render, title="Peer Disclosure Benchmarking", icon="⚖️", url_path="peer-disclosures"),
        "Data Quality": st.Page(p16_data_quality.render, title="Data Quality & Validation", icon="✅", url_path="data-quality"),
        "Robinhood Case Study": st.Page(p22_robinhood_case_study.render, title="Robinhood Case Study", icon="🪙", url_path="robinhood-case-study"),
        "Financial Performance": st.Page(p23_financial_performance.render, title="Financial Performance", icon="📊", url_path="financial-performance"),
        "Retail Category Model": st.Page(p24_retail_finance.render, title="Retail Category Model", icon="🛍️", url_path="retail-category-model"),
        "Revenue Forecast": st.Page(p_forward.render, title="Revenue Forecast", icon="📈", url_path="revenue-forecast"),
        "Research Note": st.Page(p_study.render, title="Research Note", icon="🔬", url_path="research-note"),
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
            guide_targets["Research Note"],
            guide_targets["Financial Performance"],
            guide_targets["Retail Category Model"],
        ],
        "SEC Reporting & Controls": [
            guide_targets["SEC Footnote Disclosures"],
            guide_targets["MD&A Analysis"],
            guide_targets["Internal Controls & Tie-Outs"],
            guide_targets["GAAP / SEC Disclosure Checklist"],
            guide_targets["Peer Disclosure Benchmarking"],
            guide_targets["Data Quality"],
            guide_targets["Robinhood Case Study"],
        ],
    }

    nav = st.navigation(pages)

    with st.sidebar:
        st.page_link(guide_page, label="App Guide", icon="🧭")

    sec_footnotes_page = guide_targets["SEC Footnote Disclosures"]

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

        # Small launcher for the existing, opt-in SEC disclosure AI support.
        with st.popover("✨", help="AI disclosure helper"):
            ai_cfg = get_ai_config()
            st.markdown("**TickerBell AI helper**")
            st.caption(
                "Use the SEC Footnote Disclosures page to generate a source-linked "
                "summary of an extracted filing passage. AI output requires human review."
            )
            if ai_cfg.enabled:
                st.success(f"External AI is enabled ({ai_cfg.provider}).")
            else:
                st.info("External AI is off. The footnote page uses a deterministic preview.")
            st.page_link(sec_footnotes_page, label="Open SEC Footnote Disclosures", icon="📜")

    nav.run()


if __name__ == "__main__":
    main()
