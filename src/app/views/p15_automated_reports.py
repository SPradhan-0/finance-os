"""Page 15: Automated Financial Reports."""

from __future__ import annotations

from pathlib import Path
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import render_page_header
from src.config import DOCS_DIR, OUTPUTS_DIR


def render() -> None:
    render_page_header(
        "Automated Financial Reports",
        "Download institutional Excel Online workbooks, PowerPoint executive deck, and research documentation",
        data_badge="Automated Deliverables",
    )

    xlsx_path = OUTPUTS_DIR / "Finance_OS_Report.xlsx"
    pptx_path = OUTPUTS_DIR / "Finance_OS_Presentation.pptx"
    paper_path = DOCS_DIR / "research_paper.md"
    exec_path = DOCS_DIR / "executive_summary.md"

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("#### Excel Workbook (Live Formulas)")
        if xlsx_path.exists():
            st.download_button(
                "Download Finance_OS_Report.xlsx",
                data=xlsx_path.read_bytes(),
                file_name="Finance_OS_Report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            st.caption(f"Size: {xlsx_path.stat().st_size / 1024:,.1f} KB")
        else:
            st.info("Run Excel report generator to create Finance_OS_Report.xlsx.")

    with c2:
        st.markdown("#### Executive Presentation")
        if pptx_path.exists():
            st.download_button(
                "Download Finance_OS_Presentation.pptx",
                data=pptx_path.read_bytes(),
                file_name="Finance_OS_Presentation.pptx",
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
            st.caption(f"Size: {pptx_path.stat().st_size / 1024:,.1f} KB")
        else:
            st.info("Run presentation generator to create Finance_OS_Presentation.pptx.")

    with c3:
        st.markdown("#### Econometric Research Paper")
        if paper_path.exists():
            st.download_button(
                "Download research_paper.md",
                data=paper_path.read_text(encoding="utf-8"),
                file_name="research_paper.md",
                mime="text/markdown",
            )
        else:
            st.info("Research paper will appear once docs are generated.")

    if exec_path.exists():
        st.divider()
        st.markdown("### Executive Summary Preview")
        st.markdown(exec_path.read_text(encoding="utf-8"))
    else:
        st.divider()
        st.markdown("### Latest Universe Summary")
        ratios = load_table("financial_ratios")
        if not ratios.empty:
            st.dataframe(ratios.sort_values("calendar_quarter").groupby("ticker").tail(1), use_container_width=True, hide_index=True)
