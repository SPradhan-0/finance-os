"""Page 5: Company Benchmarking."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import SECTOR_COLORS, TICKER_COLORS, apply_plotly_theme, render_page_header


def render(show_header: bool = True) -> None:
    if show_header:
        render_page_header(
            "Company Benchmarking",
            "Cross-company and cross-sector comparison of staples and software",
            data_badge="Reported GAAP Actuals",
        )

    ratios = load_table("financial_ratios")
    if ratios.empty:
        st.warning("No ratio data available.")
        return

    metrics_map = {
        "Operating Margin (%)": "operating_margin_pct",
        "Gross Margin (%)": "gross_margin_pct",
        "Net Margin (%)": "net_margin_pct",
        "FCF Margin (%)": "fcf_margin_pct",
        "Revenue YoY Growth (%)": "revenue_yoy_pct",
        "ROIC (%)": "roic_pct",
        "ROE (%)": "roe_pct",
        "CapEx Intensity (%)": "capex_intensity_pct",
        "Net Debt / EBITDA": "net_debt_to_ebitda",
    }

    c1, c2 = st.columns(2)
    selected_label = c1.selectbox("Benchmark Metric", list(metrics_map.keys()))
    metric_col = metrics_map[selected_label]
    selected_tickers = c2.multiselect(
        "Constituents",
        sorted(ratios["ticker"].unique().tolist()),
        default=sorted(ratios["ticker"].unique().tolist()),
    )

    sub = ratios[ratios["ticker"].isin(selected_tickers)].sort_values("calendar_quarter")
    fig_ts = px.line(sub, x="calendar_quarter", y=metric_col, color="ticker", color_discrete_map=TICKER_COLORS)
    apply_plotly_theme(fig_ts, f"Peer Time-Series Comparison: {selected_label}", selected_label)
    st.plotly_chart(fig_ts, use_container_width=True)

    # Latest 4Q averages bar & scatter
    latest_4q = (
        sub.groupby(["ticker", "sector"], as_index=False)
        .tail(4)
        .groupby(["ticker", "sector"], as_index=False)
        .agg(
            avg_rev_growth=("revenue_yoy_pct", "mean"),
            avg_op_margin=("operating_margin_pct", "mean"),
            avg_roic=("roic_pct", "mean"),
            avg_fcf_margin=("fcf_margin_pct", "mean"),
            avg_capex_int=("capex_intensity_pct", "mean"),
        )
    )

    col_a, col_b = st.columns(2)
    with col_a:
        fig_sc = px.scatter(
            latest_4q,
            x="avg_rev_growth",
            y="avg_op_margin",
            color="sector",
            text="ticker",
            size="avg_fcf_margin",
            color_discrete_map=SECTOR_COLORS,
        )
        fig_sc.update_traces(textposition="top center")
        apply_plotly_theme(fig_sc, "Trailing 4Q Growth vs Operating Margin (Size = FCF Margin)", "Operating Margin (%)", height=380)
        st.plotly_chart(fig_sc, use_container_width=True)
    with col_b:
        st.markdown("#### Trailing 4Q Peer Summary Table")
        st.dataframe(latest_4q.round(2), use_container_width=True, hide_index=True)
