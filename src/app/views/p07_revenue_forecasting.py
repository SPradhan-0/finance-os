"""Page 7: Revenue Forecasting."""

from __future__ import annotations

from src.app.views.forecast_shared import render_forecast_view


def render() -> None:
    render_forecast_view(
        page_title="Revenue Forecasting",
        subtitle="Multi-model rolling-origin backtesting and 4-quarter forward projections for quarterly GAAP Revenue",
        target_metric="revenue",
        metric_label="Revenue",
    )
