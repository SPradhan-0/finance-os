"""Page 6: FP&A and Variance Analysis."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import format_billions, load_table
from src.app.ui_components import apply_plotly_theme, render_page_header, render_simulation_disclaimer


def render() -> None:
    render_page_header(
        "FP&A and Variance Analysis",
        "Driver-based rolling 4Q forecasts, simulated budget vs GAAP actual variances, and 2D sensitivity",
        data_badge="GAAP Actuals vs Simulated Assumptions",
    )
    render_simulation_disclaimer("FP&A budgets, rolling forecasts, and sensitivity grids")

    rolling = load_table("fpa_rolling_forecasts")
    variance = load_table("fpa_budget_variances")
    accuracy = load_table("fpa_forecast_accuracy")
    sens = load_table("fpa_sensitivity_grid")

    if rolling.empty:
        st.warning("FP&A tables unavailable.")
        return

    ticker = st.selectbox("Select Company", sorted(rolling["ticker"].unique().tolist()))
    r_sub = rolling[rolling["ticker"] == ticker].sort_values("calendar_quarter")
    v_sub = variance[variance["ticker"] == ticker].sort_values("calendar_quarter")
    s_sub = sens[sens["ticker"] == ticker]

    tab_roll, tab_var, tab_sens = st.tabs(["Rolling 4Q Forecasts (Base/Bull/Bear)", "Budget vs Actual Variance", "2D Sensitivity Matrix"])

    with tab_roll:
        fig = go.Figure()
        act = r_sub[r_sub["scenario"] == "Actual"]
        fig.add_trace(go.Scatter(x=act["calendar_quarter"], y=act["revenue"] / 1e9, name="Historical GAAP Actual", line=dict(color="#0F172A", width=3)))
        for sc, col in (("Base", "#2563EB"), ("Bull", "#059669"), ("Bear", "#DC2626")):
            sc_df = r_sub[r_sub["scenario"] == sc]
            if not sc_df.empty and not act.empty:
                x_vals = [act["calendar_quarter"].iloc[-1]] + sc_df["calendar_quarter"].tolist()
                y_vals = [act["revenue"].iloc[-1] / 1e9] + (sc_df["revenue"] / 1e9).tolist()
                fig.add_trace(go.Scatter(x=x_vals, y=y_vals, name=f"{sc} Scenario (Simulated)", line=dict(color=col, dash="dash")))
        apply_plotly_theme(fig, f"{ticker}: Rolling 4-Quarter Revenue Forecast ($B)", "Revenue ($B)")
        st.plotly_chart(fig, use_container_width=True)
        disp = r_sub[r_sub["is_simulated"] == 1][["calendar_quarter", "scenario", "revenue", "operating_income", "free_cash_flow", "assumed_rev_growth_pct", "assumed_op_margin_pct"]].copy()
        for c in ("revenue", "operating_income", "free_cash_flow"):
            disp[c] = (disp[c] / 1e6).round(1)
        st.caption("Projected values in USD Millions (Simulated FP&A Assumptions).")
        st.dataframe(disp, use_container_width=True, hide_index=True)

    with tab_var:
        if not v_sub.empty:
            fig_v = go.Figure()
            fig_v.add_trace(go.Bar(x=v_sub["calendar_quarter"], y=v_sub["budget_revenue"] / 1e9, name="Simulated Budget ($B)", marker_color="#94A3B8"))
            fig_v.add_trace(go.Bar(x=v_sub["calendar_quarter"], y=v_sub["actual_revenue"] / 1e9, name="GAAP Actual ($B)", marker_color="#4F46E5"))
            apply_plotly_theme(fig_v, f"{ticker}: Simulated Budget vs Reported GAAP Revenue ($B)", "USD ($B)")
            st.plotly_chart(fig_v, use_container_width=True)
            st.dataframe(
                v_sub[["calendar_quarter", "budget_revenue", "actual_revenue", "revenue_variance_usd", "revenue_variance_pct", "revenue_status", "opinc_variance_pct"]].round(2),
                use_container_width=True,
                hide_index=True,
            )
            if not accuracy.empty:
                st.markdown("#### Simulated Budget Backtest Accuracy")
                st.dataframe(accuracy[accuracy["ticker"] == ticker].round(2), use_container_width=True, hide_index=True)

    with tab_sens:
        if not s_sub.empty:
            piv = s_sub.pivot(index="rev_growth_shock_pp", columns="op_margin_shock_pp", values="projected_annual_opinc") / 1e9
            fig_hm = px.imshow(
                piv,
                text_auto=".2f",
                color_continuous_scale="Blues",
                labels=dict(x="Operating Margin Shock (pp)", y="Revenue Growth Shock (pp)", color="Annual OpInc ($B)"),
            )
            apply_plotly_theme(fig_hm, f"{ticker}: Forward Annual Operating Income Sensitivity ($B)", "Rev Growth Shock (pp)", height=380)
            st.plotly_chart(fig_hm, use_container_width=True)
