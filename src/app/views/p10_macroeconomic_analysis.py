"""Page 10: Macroeconomic Analysis."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header


def render() -> None:
    render_page_header(
        "Macroeconomic Analysis",
        "FRED macroeconomic indicators (2013–2026) and empirical co-movement with corporate fundamentals",
        data_badge="FRED Public Data Actuals",
    )

    macro = load_table("macro_quarterly")
    panel = load_table("panel_dataset")
    ratios = load_table("financial_ratios")

    if macro.empty:
        st.warning("Macroeconomic table is empty.")
        return

    macro_recent = macro[macro["calendar_quarter"] >= "2013Q1"].sort_values("calendar_quarter")

    series_options = {
        "CPI Inflation YoY (%)": "cpiaucsl_yoy_pct",
        "Producer Price Index YoY (%)": "ppiaco_yoy_pct",
        "Federal Funds Rate (%)": "fedfunds_level",
        "Real GDP YoY (%)": "gdpc1_yoy_pct",
        "Consumer Spending (PCE) YoY (%)": "pce_yoy_pct",
        "Unemployment Rate (%)": "unrate_level",
        "10Y Treasury Yield (%)": "dgs10_level",
        "Broad USD FX Index YoY (%)": "dtwexbgs_yoy_pct",
    }

    selected = st.multiselect(
        "Select Macroeconomic Indicators",
        list(series_options.keys()),
        default=["CPI Inflation YoY (%)", "Federal Funds Rate (%)", "Consumer Spending (PCE) YoY (%)", "10Y Treasury Yield (%)"],
    )

    fig = go.Figure()
    for label in selected:
        col = series_options[label]
        if col in macro_recent.columns:
            fig.add_trace(go.Scatter(x=macro_recent["calendar_quarter"], y=macro_recent[col], name=label))
    apply_plotly_theme(fig, "Quarterly Macroeconomic Indicators (FRED)", "Percent / YoY %")
    st.plotly_chart(fig, use_container_width=True)

    if not panel.empty and not ratios.empty:
        merged = panel.merge(
            ratios[["ticker", "calendar_quarter", "revenue_yoy_pct", "operating_margin_pct", "capex_intensity_pct"]],
            on=["ticker", "calendar_quarter"],
            how="inner",
        )
        corr_cols = [
            "revenue_yoy_pct",
            "operating_margin_pct",
            "capex_intensity_pct",
            "cpiaucsl_yoy_pct",
            "ppiaco_yoy_pct",
            "pce_yoy_pct",
            "gdpc1_yoy_pct",
            "fedfunds_level",
            "dgs10_level",
            "dtwexbgs_yoy_pct",
            "unrate_level",
        ]
        avail = [c for c in corr_cols if c in merged.columns]
        corr_mat = merged[avail].corr().round(2)
        fig_hm = px.imshow(corr_mat, text_auto=True, color_continuous_scale="RdBu_r", zmin=-1, zmax=1)
        apply_plotly_theme(fig_hm, "Cross-Panel Correlation Matrix: Corporate KPIs vs Macro Variables", "", height=500)
        st.plotly_chart(fig_hm, use_container_width=True)
