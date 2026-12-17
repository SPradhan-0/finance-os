"""Page 11: Econometric Research."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header


def render(show_header: bool = True) -> None:
    if show_header:
        render_page_header(
            "Econometric Research",
            "How macro conditions line up with results across staples and software",
            data_badge="Association, not a cause",
        )

    st.warning(
        "**Methodological Caution:** Panel regression coefficients measure empirical conditional associations across 6 firms (`Technology` vs. `Consumer Staples`) and do not establish structural causality. Robust / entity-clustered standard errors are reported throughout.",
        icon="⚠️",
    )

    coefs = load_table("econometric_coefficients")
    hausman = load_table("econometric_hausman_tests")
    vif = load_table("econometric_vif")
    diag = load_table("econometric_diagnostics")
    stat = load_table("econometric_stationarity")

    if coefs.empty:
        st.warning("Econometric output tables are empty.")
        return

    specs = coefs["specification"].unique().tolist()
    spec = st.selectbox("Select Empirical Hypothesis / Specification", specs)

    c_sub = coefs[coefs["specification"] == spec]
    est_filter = st.multiselect(
        "Estimators",
        c_sub["estimator"].unique().tolist(),
        default=c_sub["estimator"].unique().tolist(),
    )
    c_disp = c_sub[c_sub["estimator"].isin(est_filter)]

    fig_c = px.bar(
        c_disp[c_disp["variable"] != "const"],
        x="variable",
        y="coef",
        color="estimator",
        barmode="group",
        error_y="std_err",
    )
    apply_plotly_theme(fig_c, f"Coefficient Estimates (+/- 1 SE): {spec}", "Coefficient", height=400)
    st.plotly_chart(fig_c, use_container_width=True)

    st.markdown("#### Full Estimation Table")
    st.dataframe(c_disp, use_container_width=True, hide_index=True)

    tab_h, tab_v, tab_d, tab_s = st.tabs(
        ["Hausman Tests (FE vs RE)", "VIF Multicollinearity", "Residual Diagnostics", "Stationarity (ADF & KPSS)"]
    )
    with tab_h:
        st.dataframe(hausman, use_container_width=True, hide_index=True)
    with tab_v:
        st.dataframe(vif[vif["specification"] == spec] if not vif.empty else vif, use_container_width=True, hide_index=True)
    with tab_d:
        st.dataframe(diag[diag["model_label"] == spec] if not diag.empty else diag, use_container_width=True, hide_index=True)
    with tab_s:
        st.dataframe(stat, use_container_width=True, hide_index=True)
