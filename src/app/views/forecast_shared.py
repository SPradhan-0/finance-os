"""Shared rendering helper for Revenue, Expense, and Cash Flow forecasting views."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header, render_simulation_disclaimer


def render_forecast_view(
    page_title: str,
    subtitle: str,
    target_metric: str,
    metric_label: str,
    show_header: bool = True,
) -> None:
    """Render rolling-origin evaluation and forward prediction intervals for a target metric."""
    if show_header:
        render_page_header(
            page_title,
            subtitle,
            data_badge="Time-Split Backtest & Simulated Forward Forecast",
        )
        render_simulation_disclaimer(f"out-of-sample {metric_label.lower()} forecasts and prediction intervals")

    eval_df = load_table("forecast_evaluations")
    fc_df = load_table("forecast_series")
    ratios_df = load_table("financial_ratios")
    panel_df = load_table("panel_dataset")

    if eval_df.empty or fc_df.empty:
        st.warning("Forecast tables are empty.")
        return

    tickers = sorted(eval_df["ticker"].unique().tolist())
    c1, c2 = st.columns(2)
    ticker = c1.selectbox("Company", tickers, key=f"fc_ticker_{target_metric}")

    e_sub = eval_df[(eval_df["ticker"] == ticker) & (eval_df["target_metric"] == target_metric)].sort_values("rmse")
    models = e_sub["model_name"].tolist()
    if not models:
        st.warning(f"No forecast models available for {ticker} - {target_metric}.")
        return
    model_name = c2.selectbox("Forecasting Model", models, index=0, key=f"fc_model_{target_metric}")

    f_sub = fc_df[
        (fc_df["ticker"] == ticker)
        & (fc_df["target_metric"] == target_metric)
        & (fc_df["model_name"] == model_name)
    ].sort_values("calendar_quarter")

    # Actual historical trajectory
    if target_metric == "revenue":
        hist = ratios_df[ratios_df["ticker"] == ticker][["calendar_quarter", "revenue"]].rename(columns={"revenue": "actual"})
    elif target_metric == "total_operating_costs":
        p = panel_df[panel_df["ticker"] == ticker].copy()
        p["actual"] = p["revenue"] - p["operating_income"]
        hist = p[["calendar_quarter", "actual"]]
    else:
        hist = ratios_df[ratios_df["ticker"] == ticker][["calendar_quarter", "free_cash_flow"]].rename(columns={"free_cash_flow": "actual"})
    hist = hist.sort_values("calendar_quarter").tail(24)

    bt = f_sub[f_sub["record_type"] == "backtest"]
    fwd = f_sub[f_sub["record_type"] == "forward_forecast"]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hist["calendar_quarter"],
            y=hist["actual"] / 1e9,
            name="Historical GAAP Actual",
            line=dict(color="#0F172A", width=2.8),
        )
    )
    if not bt.empty:
        fig.add_trace(
            go.Scatter(
                x=bt["calendar_quarter"],
                y=bt["predicted_value"] / 1e9,
                name="Rolling-Origin Backtest (OOS)",
                line=dict(color="#4F46E5", dash="dot", width=2.2),
            )
        )
    if not fwd.empty:
        # 95% PI band
        fig.add_trace(
            go.Scatter(
                x=fwd["calendar_quarter"].tolist() + fwd["calendar_quarter"].tolist()[::-1],
                y=(fwd["pi95_high"] / 1e9).tolist() + (fwd["pi95_low"] / 1e9).tolist()[::-1],
                fill="toself",
                fillcolor="rgba(37, 99, 235, 0.12)",
                line=dict(color="rgba(255,255,255,0)"),
                name="95% Prediction Interval",
            )
        )
        # 80% PI band
        fig.add_trace(
            go.Scatter(
                x=fwd["calendar_quarter"].tolist() + fwd["calendar_quarter"].tolist()[::-1],
                y=(fwd["pi80_high"] / 1e9).tolist() + (fwd["pi80_low"] / 1e9).tolist()[::-1],
                fill="toself",
                fillcolor="rgba(37, 99, 235, 0.24)",
                line=dict(color="rgba(255,255,255,0)"),
                name="80% Prediction Interval",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=fwd["calendar_quarter"],
                y=fwd["predicted_value"] / 1e9,
                name=f"Forward Forecast ({model_name})",
                line=dict(color="#059669", dash="dash", width=2.8),
                mode="lines+markers",
            )
        )

    apply_plotly_theme(fig, f"{ticker}: {metric_label} — Rolling Backtest & 4Q Forward Forecast ($B)", f"{metric_label} ($B)")
    st.plotly_chart(fig, use_container_width=True)

    c_l, c_r = st.columns([1.15, 1.0])
    with c_l:
        st.markdown("#### Model Leaderboard (Rolling-Origin Out-of-Sample)")
        disp_e = e_sub[["model_name", "eval_quarters", "mae", "rmse", "mape_pct", "forecast_bias", "is_best_model"]].copy()
        for col in ("mae", "rmse", "forecast_bias"):
            disp_e[col] = (disp_e[col] / 1e6).round(1)
        st.caption("MAE, RMSE, and Bias in USD Millions.")
        st.dataframe(disp_e, use_container_width=True, hide_index=True)

    with c_r:
        st.markdown("#### Forward 4-Quarter Projections ($M)")
        if not fwd.empty:
            disp_f = fwd[["calendar_quarter", "predicted_value", "pi80_low", "pi80_high", "pi95_low", "pi95_high"]].copy()
            for col in ("predicted_value", "pi80_low", "pi80_high", "pi95_low", "pi95_high"):
                disp_f[col] = (disp_f[col] / 1e6).round(1)
            st.dataframe(disp_f, use_container_width=True, hide_index=True)
