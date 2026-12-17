"""Page 8: Expense Forecasting."""

from __future__ import annotations

from src.app.views.forecast_shared import render_forecast_view


def render() -> None:
    render_forecast_view(
        page_title="Expense Forecasting",
        subtitle="Forecasting total operating costs (COGS + OpEx = Revenue - Operating Income) with zero-leakage validation",
        target_metric="total_operating_costs",
        metric_label="Total Operating Costs",
    )
