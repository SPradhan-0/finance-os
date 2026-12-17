"""Historical, like-for-like financial period comparisons."""

from __future__ import annotations

import numpy as np
import pandas as pd


PERFORMANCE_METRICS: dict[str, str] = {
    "revenue": "Revenue",
    "gross_profit": "Gross profit",
    "operating_income": "Operating income",
    "net_income": "Net income",
    "free_cash_flow": "Free cash flow",
}


def historical_variances(
    quarterly: pd.DataFrame,
    annual: pd.DataFrame,
    ticker: str,
    period: str,
) -> pd.DataFrame:
    """Compare a chosen fiscal quarter/YTD/annual period with prior-year actuals.

    Quarterly and YTD rows use the company's fiscal calendar, not calendar-year
    assumptions. YTD comparisons are marked incomplete unless both sides contain
    every quarter through the selected fiscal quarter.
    """
    empty = pd.DataFrame(columns=[
        "metric", "current_value", "comparison_value", "variance", "variance_pct", "status"
    ])
    q = quarterly[quarterly["ticker"].eq(ticker)].copy() if "ticker" in quarterly else quarterly.copy()
    a = annual[annual["ticker"].eq(ticker)].copy() if "ticker" in annual else annual.copy()
    if period == "Annual":
        if a.empty:
            return empty
        if "free_cash_flow" not in a.columns and {"operating_cash_flow", "capex"}.issubset(a.columns):
            a["free_cash_flow"] = a["operating_cash_flow"] - a["capex"]
        a["period_end_date"] = pd.to_datetime(a["period_end_date"], errors="coerce")
        a = a.sort_values("period_end_date")
        current = a.iloc[-1]
        previous_rows = a[a["fiscal_year"].eq(current["fiscal_year"] - 1)]
        if previous_rows.empty:
            return empty
        previous = previous_rows.iloc[-1]
        metric_names = [m for m in PERFORMANCE_METRICS if m in a.columns]
        current_values = current
        prior_values = previous
        comparable = True
        period_note = "Annual filing vs prior fiscal year"
    else:
        if q.empty:
            return empty
        q["period_end_date"] = pd.to_datetime(q["period_end_date"], errors="coerce")
        if "free_cash_flow" not in q.columns and {"operating_cash_flow", "capex"}.issubset(q.columns):
            q["free_cash_flow"] = q["operating_cash_flow"] - q["capex"]
        q = q.sort_values("period_end_date")
        latest = q.iloc[-1]
        end_month = int(latest.get("fiscal_year_end_month", 12))
        q["fiscal_year"] = q["period_end_date"].dt.year + (q["period_end_date"].dt.month.gt(end_month)).astype(int)
        start_month = (end_month % 12) + 1
        q["fiscal_quarter"] = (((q["period_end_date"].dt.month - start_month) % 12) // 3) + 1
        latest = q.iloc[-1]
        current_fy = int(latest["fiscal_year"])
        current_fq = int(latest["fiscal_quarter"])
        prior_periods = q[
            q["fiscal_year"].eq(current_fy - 1) & q["fiscal_quarter"].eq(current_fq)
        ]
        if prior_periods.empty:
            return empty
        prior_q = prior_periods.iloc[-1]
        metric_names = [m for m in PERFORMANCE_METRICS if m in q.columns]
        if period == "Quarterly":
            current_values, prior_values = latest, prior_q
            comparable = True
            period_note = "Fiscal quarter vs same fiscal quarter last year"
        else:
            cur_ytd = q[q["fiscal_year"].eq(current_fy) & q["fiscal_quarter"].le(current_fq)]
            prev_ytd = q[q["fiscal_year"].eq(current_fy - 1) & q["fiscal_quarter"].le(current_fq)]
            current_values = cur_ytd[metric_names].sum(min_count=current_fq)
            prior_values = prev_ytd[metric_names].sum(min_count=current_fq)
            comparable = len(cur_ytd) == current_fq and len(prev_ytd) == current_fq
            period_note = "Fiscal year-to-date vs same fiscal year-to-date last year"

    rows: list[dict[str, object]] = []
    for metric in metric_names:
        current_value = pd.to_numeric(current_values.get(metric), errors="coerce")
        comparison_value = pd.to_numeric(prior_values.get(metric), errors="coerce")
        variance = current_value - comparison_value if pd.notna(current_value) and pd.notna(comparison_value) else np.nan
        variance_pct = variance / abs(comparison_value) * 100 if pd.notna(variance) and comparison_value != 0 else np.nan
        status = period_note if comparable else "Incomplete or non-comparable YTD coverage"
        if (pd.isna(current_value) or pd.isna(comparison_value)) and comparable:
            status = "Insufficient source data"
        rows.append({
            "metric": PERFORMANCE_METRICS[metric], "current_value": current_value,
            "comparison_value": comparison_value, "variance": variance,
            "variance_pct": variance_pct, "status": status,
        })
    return pd.DataFrame(rows)
