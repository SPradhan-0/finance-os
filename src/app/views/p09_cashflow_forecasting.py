"""Page 9: Cash Flow Forecasting."""

from __future__ import annotations

from src.app.views.forecast_shared import render_forecast_view


def render() -> None:
    render_forecast_view(
        page_title="Cash Flow Forecasting",
        subtitle="Free Cash Flow (Operating CF - CapEx) out-of-sample forecasting and prediction intervals",
        target_metric="free_cash_flow",
        metric_label="Free Cash Flow",
    )
