"""Page 12: Risk and Monte Carlo Simulations."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import format_billions, load_table
from src.app.ui_components import apply_plotly_theme, render_page_header, render_simulation_disclaimer
from src.risk.monte_carlo import simulate_company_paths


def render() -> None:
    render_page_header(
        "Risk and Monte Carlo Simulations",
        "Stochastic forward Revenue, Operating Income, and Free Cash Flow distributions (2,000+ iterations) & stress tests",
        data_badge="Stochastic Simulation (Model Output)",
    )
    render_simulation_disclaimer("Monte Carlo distributions and macro stress scenarios")

    mc_sum = load_table("risk_monte_carlo_summary")
    stress = load_table("risk_stress_scenarios")
    ratios = load_table("financial_ratios")

    if mc_sum.empty or ratios.empty:
        st.warning("Monte Carlo tables are empty.")
        return

    c1, c2, c3 = st.columns(3)
    ticker = c1.selectbox("Company", sorted(mc_sum["ticker"].unique().tolist()))
    n_sims = c2.slider("Interactive Simulation Paths", min_value=1000, max_value=5000, value=2000, step=500)
    vol_mult = c3.slider("Volatility Multiplier", min_value=0.5, max_value=2.0, value=1.0, step=0.1)

    row_rev = mc_sum[(mc_sum["ticker"] == ticker) & (mc_sum["metric"] == "Revenue")].iloc[0]
    r_sub = ratios[ratios["ticker"] == ticker].sort_values("calendar_quarter")
    ttm = r_sub.tail(4)
    ttm_rev = float(ttm["revenue"].sum())
    ttm_opinc = float(ttm["operating_income"].sum())
    ttm_ocf = float(ttm["operating_cash_flow"].sum())
    ocf_ratio = max(0.7, min(1.8, ttm_ocf / ttm_opinc)) if ttm_opinc > 0 else 1.10
    capex_mean = float(r_sub.tail(24)["capex_intensity_pct"].mean())

    paths = simulate_company_paths(
        ttm_revenue=ttm_rev,
        mean_rev_growth_pct=float(row_rev["assumption_mean_growth_pct"]),
        std_rev_growth_pct=float(row_rev["assumption_std_growth_pct"]) * vol_mult,
        mean_op_margin_pct=float(row_rev["assumption_mean_op_margin_pct"]),
        std_op_margin_pct=float(row_rev["assumption_std_op_margin_pct"]) * vol_mult,
        mean_capex_int_pct=capex_mean,
        ocf_to_opinc_ratio=ocf_ratio,
        corr_growth_margin=float(row_rev["assumption_corr_g_om"]),
        n_sims=n_sims,
        seed=42,
    )

    st.caption(
        f"**Disclosed Distributional Assumptions:** Revenue Growth ~ N({row_rev['assumption_mean_growth_pct']}%, {row_rev['assumption_std_growth_pct'] * vol_mult:.2f}%), "
        f"Operating Margin ~ N({row_rev['assumption_mean_op_margin_pct']}%, {row_rev['assumption_std_op_margin_pct'] * vol_mult:.2f}%), "
        f"Correlation(g, margin) = {row_rev['assumption_corr_g_om']}"
    )

    k1, k2, k3 = st.columns(3)
    k1.metric("Simulated Revenue P50", format_billions(paths["sim_revenue"].median()), f"P5–P95: {format_billions(paths['sim_revenue'].quantile(0.05))} – {format_billions(paths['sim_revenue'].quantile(0.95))}")
    k2.metric("Simulated Op. Income P50", format_billions(paths["sim_operating_income"].median()))
    k3.metric("Simulated FCF P50", format_billions(paths["sim_free_cash_flow"].median()), f"P(FCF < 0): {(paths['sim_free_cash_flow'] < 0).mean()*100:.2f}%")

    col_a, col_b = st.columns(2)
    with col_a:
        fig_h1 = px.histogram(paths, x="sim_revenue", nbins=50, color_discrete_sequence=["#4F46E5"])
        apply_plotly_theme(fig_h1, f"{ticker}: Simulated 1Y Forward Revenue Distribution ({n_sims:,} paths)", "Revenue ($)", height=360)
        st.plotly_chart(fig_h1, use_container_width=True)
    with col_b:
        fig_h2 = px.histogram(paths, x="sim_free_cash_flow", nbins=50, color_discrete_sequence=["#059669"])
        apply_plotly_theme(fig_h2, f"{ticker}: Simulated 1Y Forward Free Cash Flow Distribution", "Free Cash Flow ($)", height=360)
        st.plotly_chart(fig_h2, use_container_width=True)

    st.markdown("#### Macro Stress Test Scenarios (Pre-Computed 2,000-Iteration Suite)")
    st_sub = stress[stress["ticker"] == ticker].copy()
    for c in ("mean", "std", "p05", "p50", "p95"):
        st_sub[c] = (st_sub[c] / 1e9).round(2)
    st.caption("Dollar metrics shown in USD Billions.")
    st.dataframe(
        st_sub[["scenario", "metric", "p05", "p50", "p95", "mean", "prob_negative_pct"]],
        use_container_width=True,
        hide_index=True,
    )
