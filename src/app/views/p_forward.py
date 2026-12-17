"""One forward-looking page: revenue backtest, scenarios, and the other two lines."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header, render_simulation_disclaimer
from src.app.views.forecast_shared import render_forecast_view


def render() -> None:
    render_page_header(
        "Forward look",
        "A revenue backtest, then bull, base, and bear paths. None of this is company guidance",
        data_badge="Model, not guidance",
    )
    render_simulation_disclaimer("forward paths")

    render_forecast_view(
        page_title="Revenue",
        subtitle="",
        target_metric="revenue",
        metric_label="Revenue",
        show_header=False,
    )
    st.divider()
    st.subheader("Bull, base, and bear scenarios")
    _render_scenarios()


def _render_scenarios() -> None:
    rolling = load_table("fpa_rolling_forecasts")
    if rolling.empty:
        st.info("Scenario paths are not in the database.")
        return

    st.caption(
        "Base, bull, and bear extend the recent growth and margin with stated shocks. "
        "They are stored with is_simulated = 1. I did not receive a budget from these companies, "
        "so there is no budget-versus-actual on this page."
    )
    ticker = st.selectbox("Company", sorted(rolling["ticker"].unique().tolist()), key="scenario_ticker")
    sub = rolling[(rolling["ticker"] == ticker) & (rolling["record_type"].isin(["historical_actual", "rolling_forecast"]))]
    sub = sub.sort_values("calendar_quarter")

    colors = {"Actual": "#233B5D", "Base": "#4F7FEA", "Bull": "#29958E", "Bear": "#C18443"}
    fig = go.Figure()
    for scenario, piece in sub.groupby("scenario"):
        fig.add_trace(
            go.Scatter(
                x=piece["calendar_quarter"],
                y=piece["revenue"] / 1e9,
                name=str(scenario),
                line=dict(color=colors.get(str(scenario), "#6D8FE0"), width=2.4, dash="solid" if scenario == "Actual" else "dash"),
            )
        )
    apply_plotly_theme(fig, f"{ticker}: revenue history and four-quarter scenarios ($B)", "Revenue ($B)", height=420)
    st.plotly_chart(fig, use_container_width=True)

    forward = sub[sub["record_type"] == "rolling_forecast"][
        ["calendar_quarter", "scenario", "revenue", "operating_income", "free_cash_flow", "assumed_rev_growth_pct", "assumed_op_margin_pct"]
    ].copy()
    for col in ("revenue", "operating_income", "free_cash_flow"):
        forward[col] = (forward[col] / 1e6).round(1)
    st.caption("Forward quarters in millions of dollars. Growth and margin columns are the assumptions, not reported results.")
    st.dataframe(forward, use_container_width=True, hide_index=True)
