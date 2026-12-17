"""Study note plus the regressions and a quiet corner for simulated ranges."""

from __future__ import annotations

import streamlit as st

from src.app.data_loader import load_table
from src.app.study_copy import compose_study_note
from src.app.ui_components import render_page_header
from src.app.views.p11_econometric_research import render as render_econometrics


def render() -> None:
    render_page_header(
        "Study note",
        "What I would actually say about this panel, then the tables underneath",
        data_badge="Association, not a cause",
    )

    ratios = load_table("financial_ratios")
    companies = load_table("companies")
    coefs = load_table("econometric_coefficients")
    vif = load_table("econometric_vif")
    if ratios.empty or companies.empty:
        st.warning("The panel tables are empty.")
        return

    st.markdown(compose_study_note(ratios, companies, coefs, vif))

    with st.expander("Regression tables and diagnostics"):
        st.caption("Open these details to inspect model coefficients and diagnostic checks.")
        render_econometrics(show_header=False)

    with st.expander("Coverage"):
        audit = load_table("data_quality_audit")
        if audit.empty:
            st.info("No coverage table.")
        else:
            st.dataframe(
                audit[
                    [
                        "ticker",
                        "quarters_count",
                        "min_quarter",
                        "max_quarter",
                        "duplicate_keys",
                        "core_completeness_pct",
                        "derived_q4_quarters",
                    ]
                ],
                use_container_width=True,
                hide_index=True,
            )
            st.caption(
                "Derived fourth quarters are year-minus-nine-months, kept on the original filing rather than a later restatement. "
                "Core completeness counts ten statement lines. Optional tags such as R&D are allowed to be missing."
            )
