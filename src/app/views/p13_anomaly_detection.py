"""Page 13: Anomaly Detection."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header


def render() -> None:
    render_page_header(
        "Anomaly Detection",
        "Statistical outlier screening via Z-score thresholds and Isolation Forest across GAAP ratios",
        data_badge="Statistical Outlier Screening (Non-Fraud)",
    )

    st.info(
        "**Interpretation Policy:** Flagged quarters represent **statistical outliers** (e.g., unusual macro shocks, tax reform impacts, M&A transitions, or seasonal spikes) and **never imply accounting fraud or irregularity**.",
        icon="🔍",
    )

    anom = load_table("statistical_anomalies")
    if anom.empty:
        st.warning("Anomaly detection table is empty.")
        return

    c1, c2 = st.columns(2)
    tickers = ["All"] + sorted(anom["ticker"].unique().tolist())
    sel_t = c1.selectbox("Filter by Company", tickers)
    only_outliers = c2.checkbox("Show Flagged Statistical Outliers Only", value=True)

    sub = anom if sel_t == "All" else anom[anom["ticker"] == sel_t]
    fig = px.scatter(
        sub,
        x="calendar_quarter",
        y="max_abs_zscore",
        color="classification_label",
        symbol="ticker",
        hover_data=["ticker", "detection_method", "trigger_drivers"],
        color_discrete_map={
            "Statistical Outlier (Non-Fraud)": "#DC2626",
            "Within Normal Statistical Range": "#64748B",
        },
    )
    fig.add_hline(y=2.5, line_dash="dash", line_color="#D97706", annotation_text="Z = 2.5 Threshold")
    apply_plotly_theme(fig, "Maximum Absolute KPI Z-Score Across Quarters", "Max |Z-Score|")
    st.plotly_chart(fig, use_container_width=True)

    disp = sub[sub["is_statistical_outlier"] == 1] if only_outliers else sub
    st.dataframe(
        disp[
            [
                "ticker",
                "calendar_quarter",
                "classification_label",
                "detection_method",
                "max_abs_zscore",
                "isolation_forest_score",
                "trigger_drivers",
                "revenue_yoy_pct",
                "operating_margin_pct",
            ]
        ].sort_values(["max_abs_zscore"], ascending=False),
        use_container_width=True,
        hide_index=True,
    )
