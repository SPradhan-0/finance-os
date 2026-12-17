"""Page 2: Company Explorer."""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.app.data_loader import format_billions, format_pct, load_table
from src.app.ui_components import apply_plotly_theme, render_page_header


def render() -> None:
    render_page_header(
        "Company Explorer",
        "Deep-dive fundamental, balance sheet, and equity market profile per constituent",
        data_badge="Reported GAAP + Market Actuals",
    )

    companies = load_table("companies")
    ratios = load_table("financial_ratios")
    mkt = load_table("market_quarterly")
    panel = load_table("panel_dataset")

    if companies.empty or ratios.empty:
        st.warning("Company data unavailable.")
        return

    ticker = st.selectbox("Select Company", companies["ticker"].tolist())
    comp_meta = companies[companies["ticker"] == ticker].iloc[0]
    r_sub = ratios[ratios["ticker"] == ticker].sort_values("calendar_quarter")
    p_sub = panel[panel["ticker"] == ticker].sort_values("calendar_quarter")
    m_sub = mkt[mkt["ticker"] == ticker].sort_values("calendar_quarter") if not mkt.empty else None

    st.caption(
        f"**{comp_meta['name']}** | Sector: `{comp_meta['sector']}` | Industry: `{comp_meta['industry']}` | SEC CIK: `{comp_meta['cik']}` | FY End Month: `{comp_meta['fiscal_year_end_month']}`"
    )

    latest = r_sub.iloc[-1]
    ttm = r_sub.tail(4)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Latest Quarter", str(latest["calendar_quarter"]), str(latest["period_end_date"]))
    c2.metric("TTM Revenue", format_billions(ttm["revenue"].sum()), format_pct(latest["revenue_yoy_pct"]) + " YoY")
    c3.metric("Operating Margin", format_pct(latest["operating_margin_pct"]))
    c4.metric("TTM Free Cash Flow", format_billions(ttm["free_cash_flow"].sum()))
    last_px = f"${m_sub['quarter_end_close'].iloc[-1]:,.2f}" if m_sub is not None and not m_sub.empty else "N/A"
    c5.metric("Quarter-End Share Price", last_px)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=r_sub["calendar_quarter"], y=r_sub["revenue"] / 1e9, name="Revenue ($B)", marker_color="#4F46E5", opacity=0.8),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=r_sub["calendar_quarter"], y=r_sub["operating_margin_pct"], name="Operating Margin (%)", line=dict(color="#278B91", width=2.5)),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Revenue ($B)", secondary_y=False)
    fig.update_yaxes(title_text="Operating Margin (%)", secondary_y=True)
    apply_plotly_theme(fig, f"{ticker}: Quarterly Revenue & Operating Margin")
    st.plotly_chart(fig, use_container_width=True)

    c_l, c_r = st.columns(2)
    with c_l:
        if m_sub is not None and not m_sub.empty:
            fig_px = go.Figure()
            fig_px.add_trace(go.Scatter(x=m_sub["calendar_quarter"], y=m_sub["quarter_end_adj_close"], name="Adj Close ($)", fill="tozeroy", line=dict(color="#2563EB")))
            apply_plotly_theme(fig_px, f"{ticker}: Quarterly Adjusted Share Price ($)", "Price ($)", height=350)
            st.plotly_chart(fig_px, use_container_width=True)
    with c_r:
        fig_cf = go.Figure()
        fig_cf.add_trace(go.Bar(x=p_sub["calendar_quarter"], y=p_sub["operating_cash_flow"] / 1e9, name="Operating CF ($B)", marker_color="#3478D4"))
        fig_cf.add_trace(go.Bar(x=p_sub["calendar_quarter"], y=p_sub["capex"] / 1e9, name="CapEx ($B)", marker_color="#8AA6CF"))
        apply_plotly_theme(fig_cf, f"{ticker}: Operating Cash Flow vs CapEx ($B)", "USD ($B)", height=350)
        st.plotly_chart(fig_cf, use_container_width=True)
