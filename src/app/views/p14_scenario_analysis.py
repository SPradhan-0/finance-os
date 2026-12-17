"""Page 14: Scenario Analysis."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import format_billions, load_table
from src.app.ui_components import apply_plotly_theme, render_page_header, render_simulation_disclaimer


def render() -> None:
    render_page_header(
        "Scenario Analysis",
        "Interactive corporate sensitivity builder across Base, Bull, Bear, and custom macro assumptions",
        data_badge="Simulated Scenario Analysis",
    )
    render_simulation_disclaimer("interactive scenario assumptions and pro-forma outcomes")

    ratios = load_table("financial_ratios")
    rolling = load_table("fpa_rolling_forecasts")
    if ratios.empty:
        st.warning("Financial ratios unavailable.")
        return

    ticker = st.selectbox("Select Company", sorted(ratios["ticker"].unique().tolist()))
    r_sub = ratios[ratios["ticker"] == ticker].sort_values("calendar_quarter")
    ttm = r_sub.tail(4)
    ttm_rev = float(ttm["revenue"].sum())
    base_om = float(ttm["operating_margin_pct"].mean())
    base_capex = float(ttm["capex_intensity_pct"].mean())

    st.markdown("#### Custom Scenario Lever Controls")
    s1, s2, s3 = st.columns(3)
    rev_growth = s1.slider("Annual Revenue Growth (%)", -15.0, 35.0, round(float(ttm["revenue_yoy_pct"].mean()), 1), 0.5)
    op_margin = s2.slider("Operating Margin (%)", 0.0, 60.0, round(base_om, 1), 0.5)
    capex_int = s3.slider("CapEx Intensity (% of Rev)", 0.5, 25.0, round(base_capex, 1), 0.25)

    custom_rev = ttm_rev * (1.0 + rev_growth / 100.0)
    custom_opinc = custom_rev * (op_margin / 100.0)
    custom_fcf = custom_opinc * 1.08 - custom_rev * (capex_int / 100.0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Custom 1Y Revenue", format_billions(custom_rev), f"vs TTM {format_billions(ttm_rev)}")
    c2.metric("Custom 1Y Operating Income", format_billions(custom_opinc))
    c3.metric("Custom 1Y Free Cash Flow (Est.)", format_billions(custom_fcf))

    if not rolling.empty:
        f_sub = rolling[(rolling["ticker"] == ticker) & (rolling["is_simulated"] == 1)]
        ann_sc = (
            f_sub.groupby("scenario", as_index=False)[["revenue", "operating_income", "free_cash_flow"]]
            .sum()
        )
        custom_row = {
            "scenario": "Custom Interactive",
            "revenue": custom_rev,
            "operating_income": custom_opinc,
            "free_cash_flow": custom_fcf,
        }
        import pandas as pd
        comp_df = pd.concat([ann_sc, pd.DataFrame([custom_row])], ignore_index=True)

        fig = go.Figure()
        for col, label in (("revenue", "Revenue ($B)"), ("operating_income", "Operating Income ($B)"), ("free_cash_flow", "Free Cash Flow ($B)")):
            fig.add_trace(go.Bar(x=comp_df["scenario"], y=comp_df[col] / 1e9, name=label))
        apply_plotly_theme(fig, f"{ticker}: Annualized Scenario Comparison ($B)", "USD ($B)")
        st.plotly_chart(fig, use_container_width=True)
