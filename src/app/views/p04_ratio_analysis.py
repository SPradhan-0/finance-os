"""Page 4: Financial Ratio Analysis."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header


def render() -> None:
    render_page_header(
        "Ratios and peers",
        "Margins, DuPont, leverage, and the same metrics set next to the other five companies",
        data_badge="Reported GAAP Actuals",
    )

    ratios = load_table("financial_ratios")
    if ratios.empty:
        st.warning("Ratio table is empty.")
        return

    ticker = st.selectbox("Select Company", sorted(ratios["ticker"].unique().tolist()))
    sub = ratios[ratios["ticker"] == ticker].sort_values("calendar_quarter")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "Profitability & Margins",
            "3-Step DuPont & Capital Efficiency",
            "Liquidity & Leverage",
            "Cash Conversion & Earnings Quality",
            "Peers",
        ]
    )

    with tab1:
        fig = go.Figure()
        for col, name, color in (
            ("gross_margin_pct", "Gross Margin %", "#4289C9"),
            ("ebitda_margin_pct", "EBITDA Margin %", "#2563EB"),
            ("operating_margin_pct", "Operating Margin %", "#586FC0"),
            ("net_margin_pct", "Net Margin %", "#8579C8"),
            ("fcf_margin_pct", "FCF Margin %", "#218B91"),
        ):
            if col in sub.columns:
                fig.add_trace(go.Scatter(x=sub["calendar_quarter"], y=sub[col], name=name, line=dict(color=color)))
        apply_plotly_theme(fig, f"{ticker}: Margin Profile Over Time (%)", "Margin (%)")
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        c1, c2 = st.columns(2)
        with c1:
            fig_roic = go.Figure()
            for col, name in (("roa_pct", "ROA %"), ("roe_pct", "ROE %"), ("roic_pct", "ROIC %")):
                fig_roic.add_trace(go.Scatter(x=sub["calendar_quarter"], y=sub[col], name=name))
            apply_plotly_theme(fig_roic, f"{ticker}: Return on Capital Metrics (TTM %)", "Percent (%)", height=360)
            st.plotly_chart(fig_roic, use_container_width=True)
        with c2:
            dp_cols = ["calendar_quarter", "dupont_net_margin", "dupont_asset_turnover", "dupont_equity_multiplier", "dupont_roe_pct", "roe_pct", "dupont_identity_err_pct"]
            st.markdown("#### 3-Step DuPont Decomposition (Latest 12 Quarters)")
            st.dataframe(sub[dp_cols].tail(12).round(4), use_container_width=True, hide_index=True)

    with tab3:
        fig_lev = go.Figure()
        fig_lev.add_trace(go.Scatter(x=sub["calendar_quarter"], y=sub["current_ratio"], name="Current Ratio"))
        fig_lev.add_trace(go.Scatter(x=sub["calendar_quarter"], y=sub["quick_ratio"], name="Quick Ratio"))
        fig_lev.add_trace(go.Scatter(x=sub["calendar_quarter"], y=sub["net_debt_to_ebitda"], name="Net Debt / TTM EBITDA"))
        apply_plotly_theme(fig_lev, f"{ticker}: Liquidity & Leverage Multiples", "Ratio / Multiple")
        st.plotly_chart(fig_lev, use_container_width=True)

    with tab4:
        fig_eq = go.Figure()
        fig_eq.add_trace(go.Bar(x=sub["calendar_quarter"], y=sub["accruals_ratio"], name="Sloan Accruals Ratio", marker_color="#4F46E5"))
        fig_eq.add_trace(go.Scatter(x=sub["calendar_quarter"], y=sub["capex_intensity_pct"] / 100.0, name="CapEx Intensity (ratio)", line=dict(color="#6D8FE0")))
        apply_plotly_theme(fig_eq, f"{ticker}: Accruals Earnings Quality & CapEx Intensity", "Ratio")
        st.plotly_chart(fig_eq, use_container_width=True)
        st.dataframe(
            sub[["calendar_quarter", "ocf_to_net_income", "fcf_conversion_pct", "dso_days", "dio_days", "dpo_days", "cash_conversion_cycle_days", "accruals_ratio"]].tail(16).round(2),
            use_container_width=True,
            hide_index=True,
        )

    with tab5:
        from src.app.views.p05_company_benchmarking import render as render_peers

        render_peers(show_header=False)
