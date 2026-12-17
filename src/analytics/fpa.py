"""Corporate FP&A module: driver-based forecasts, scenarios, budgets, variances, and sensitivity."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


SCENARIO_DELTAS: dict[str, dict[str, float]] = {
    "Base": {"rev_growth_pp": 0.0, "op_margin_pp": 0.0, "capex_intensity_pp": 0.0},
    "Bull": {"rev_growth_pp": 3.0, "op_margin_pp": 1.5, "capex_intensity_pp": -0.5},
    "Bear": {"rev_growth_pp": -4.0, "op_margin_pp": -2.5, "capex_intensity_pp": 0.5},
}


def _next_quarter(cal_q: str, steps: int = 1) -> str:
    """Advance a 'YYYYQn' calendar quarter string by `steps` quarters."""
    year = int(cal_q[:4])
    q = int(cal_q[-1])
    total_q = year * 4 + (q - 1) + steps
    new_y = total_q // 4
    new_q = (total_q % 4) + 1
    return f"{new_y}Q{new_q}"


def _company_drivers(hist: pd.DataFrame) -> dict[str, float]:
    """Extract trailing 4-quarter operating drivers from historical GAAP actuals."""
    tail = hist.sort_values("calendar_quarter").tail(8)
    tail4 = tail.tail(4)

    rev_yoy = tail["revenue_yoy_pct"].dropna() if "revenue_yoy_pct" in tail.columns else pd.Series(dtype=float)
    base_growth = float(np.clip(rev_yoy.tail(4).mean(), -10.0, 25.0)) if not rev_yoy.empty else 4.0

    gm = float(tail4["gross_margin_pct"].mean()) if "gross_margin_pct" in tail4 and tail4["gross_margin_pct"].notna().any() else 50.0
    om = float(tail4["operating_margin_pct"].mean()) if "operating_margin_pct" in tail4 and tail4["operating_margin_pct"].notna().any() else 20.0
    nm = float(tail4["net_margin_pct"].mean()) if "net_margin_pct" in tail4 and tail4["net_margin_pct"].notna().any() else 15.0
    capex_int = float(tail4["capex_intensity_pct"].mean()) if "capex_intensity_pct" in tail4 and tail4["capex_intensity_pct"].notna().any() else 4.0
    ocf_margin = float(
        (tail4["operating_cash_flow"] / tail4["revenue"].replace(0, np.nan) * 100.0).mean()
    ) if "operating_cash_flow" in tail4 and tail4["operating_cash_flow"].notna().any() else (om + 3.0)

    return {
        "base_rev_growth_pct": base_growth,
        "gross_margin_pct": gm,
        "operating_margin_pct": om,
        "net_margin_pct": nm,
        "capex_intensity_pct": max(0.5, capex_int),
        "ocf_margin_pct": ocf_margin,
    }


def build_fpa_outputs(ratios_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Build FP&A tables with strict separation of GAAP actuals vs hypothetical assumptions.

    Returns:
        fpa_rolling_df: 4-quarter rolling driver-based forecasts under Base/Bull/Bear.
        fpa_variance_df: Trailing 8Q simulated budget vs reported GAAP actuals variance analysis.
        fpa_accuracy_df: Forecast accuracy metrics (MAE, RMSE, MAPE, Bias) on simulated budgets.
        fpa_sensitivity_df: 2D revenue-growth vs operating-margin sensitivity tables per ticker.
    """
    if ratios_df.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    rolling_rows: list[dict[str, Any]] = []
    variance_rows: list[dict[str, Any]] = []
    accuracy_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []

    for ticker, grp in ratios_df.groupby("ticker", sort=False):
        g = grp.sort_values("calendar_quarter").reset_index(drop=True)
        if len(g) < 8:
            continue

        company_name = str(g["company_name"].iloc[-1])
        sector = str(g["sector"].iloc[-1])
        drivers = _company_drivers(g)
        last_q = str(g["calendar_quarter"].iloc[-1])

        # 1. Include last 8 historical GAAP actual quarters clearly marked is_simulated=0
        for _, row in g.tail(8).iterrows():
            rolling_rows.append(
                {
                    "ticker": ticker,
                    "company_name": company_name,
                    "sector": sector,
                    "calendar_quarter": str(row["calendar_quarter"]),
                    "horizon_step": 0,
                    "scenario": "Actual",
                    "record_type": "historical_actual",
                    "is_simulated": 0,
                    "revenue": float(row["revenue"]) if pd.notna(row["revenue"]) else np.nan,
                    "gross_profit": float(row["gross_profit"]) if pd.notna(row["gross_profit"]) else np.nan,
                    "operating_income": float(row["operating_income"]) if pd.notna(row["operating_income"]) else np.nan,
                    "net_income": float(row["net_income"]) if pd.notna(row["net_income"]) else np.nan,
                    "operating_cash_flow": float(row["operating_cash_flow"]) if pd.notna(row["operating_cash_flow"]) else np.nan,
                    "capex": float(row["capex"]) if pd.notna(row["capex"]) else np.nan,
                    "free_cash_flow": float(row["free_cash_flow"]) if pd.notna(row["free_cash_flow"]) else np.nan,
                    "assumed_rev_growth_pct": float(row["revenue_yoy_pct"]) if pd.notna(row["revenue_yoy_pct"]) else np.nan,
                    "assumed_op_margin_pct": float(row["operating_margin_pct"]) if pd.notna(row["operating_margin_pct"]) else np.nan,
                }
            )

        # 2. Rolling 4-Quarter Driver-Based Forecast (Q+1 to Q+4) for Base, Bull, Bear
        # Anchor each future quarter Q+h to same quarter last year (t - 4 + h) for exact seasonality
        last_4 = g.tail(4).reset_index(drop=True)
        for scenario, deltas in SCENARIO_DELTAS.items():
            g_rate = (drivers["base_rev_growth_pct"] + deltas["rev_growth_pp"]) / 100.0
            op_m = max(1.0, drivers["operating_margin_pct"] + deltas["op_margin_pp"]) / 100.0
            gm = max(5.0, drivers["gross_margin_pct"] + deltas["op_margin_pp"] * 0.4) / 100.0
            nm = max(0.5, drivers["net_margin_pct"] + deltas["op_margin_pp"] * 0.8) / 100.0
            capex_i = max(0.5, drivers["capex_intensity_pct"] + deltas["capex_intensity_pp"]) / 100.0
            ocf_m = max(1.0, drivers["ocf_margin_pct"] + deltas["op_margin_pp"] * 0.85) / 100.0

            for h in range(1, 5):
                target_q = _next_quarter(last_q, h)
                prior_yr_row = last_4.iloc[h - 1]
                base_rev = float(prior_yr_row["revenue"]) if pd.notna(prior_yr_row["revenue"]) else float(last_4["revenue"].mean())
                proj_rev = base_rev * (1.0 + g_rate)
                proj_gp = proj_rev * gm
                proj_opinc = proj_rev * op_m
                proj_ni = proj_rev * nm
                proj_ocf = proj_rev * ocf_m
                proj_capex = proj_rev * capex_i
                proj_fcf = proj_ocf - proj_capex

                rolling_rows.append(
                    {
                        "ticker": ticker,
                        "company_name": company_name,
                        "sector": sector,
                        "calendar_quarter": target_q,
                        "horizon_step": h,
                        "scenario": scenario,
                        "record_type": "rolling_forecast",
                        "is_simulated": 1,
                        "revenue": round(proj_rev, 2),
                        "gross_profit": round(proj_gp, 2),
                        "operating_income": round(proj_opinc, 2),
                        "net_income": round(proj_ni, 2),
                        "operating_cash_flow": round(proj_ocf, 2),
                        "capex": round(proj_capex, 2),
                        "free_cash_flow": round(proj_fcf, 2),
                        "assumed_rev_growth_pct": round(g_rate * 100.0, 2),
                        "assumed_op_margin_pct": round(op_m * 100.0, 2),
                    }
                )

        # 3. Simulated Historical Budget vs Reported GAAP Actuals (trailing 8 quarters, zero lookahead)
        n = len(g)
        eval_start = max(8, n - 8)
        rev_errs: list[float] = []
        rev_pct_errs: list[float] = []
        opinc_errs: list[float] = []
        for idx in range(eval_start, n):
            row_curr = g.iloc[idx]
            row_yago = g.iloc[idx - 4]
            hist_window = g.iloc[max(0, idx - 8): idx]  # strictly prior to idx
            prior_growth_series = hist_window["revenue_yoy_pct"].dropna()
            assumed_g = float(np.clip(prior_growth_series.tail(4).mean(), -8.0, 20.0)) / 100.0 if not prior_growth_series.empty else 0.04
            assumed_om = float(hist_window["operating_margin_pct"].tail(4).mean()) / 100.0 if hist_window["operating_margin_pct"].notna().any() else 0.20
            assumed_fcf_m = float(hist_window["fcf_margin_pct"].tail(4).mean()) / 100.0 if hist_window["fcf_margin_pct"].notna().any() else 0.15

            if pd.isna(row_yago["revenue"]) or pd.isna(row_curr["revenue"]):
                continue

            budget_rev = float(row_yago["revenue"]) * (1.0 + assumed_g)
            actual_rev = float(row_curr["revenue"])
            rev_var = actual_rev - budget_rev
            rev_var_pct = (rev_var / budget_rev) * 100.0 if budget_rev != 0 else np.nan

            budget_opinc = budget_rev * assumed_om
            actual_opinc = float(row_curr["operating_income"]) if pd.notna(row_curr["operating_income"]) else np.nan
            opinc_var = (actual_opinc - budget_opinc) if pd.notna(actual_opinc) else np.nan
            opinc_var_pct = (opinc_var / abs(budget_opinc) * 100.0) if pd.notna(opinc_var) and budget_opinc != 0 else np.nan

            budget_fcf = budget_rev * assumed_fcf_m
            actual_fcf = float(row_curr["free_cash_flow"]) if pd.notna(row_curr["free_cash_flow"]) else np.nan
            fcf_var = (actual_fcf - budget_fcf) if pd.notna(actual_fcf) else np.nan

            rev_errs.append(actual_rev - budget_rev)
            if pd.notna(rev_var_pct):
                rev_pct_errs.append(abs(rev_var_pct))
            if pd.notna(opinc_var):
                opinc_errs.append(opinc_var)

            variance_rows.append(
                {
                    "ticker": ticker,
                    "company_name": company_name,
                    "sector": sector,
                    "calendar_quarter": str(row_curr["calendar_quarter"]),
                    "is_simulated_budget": 1,
                    "budget_revenue": round(budget_rev, 2),
                    "actual_revenue": round(actual_rev, 2),
                    "revenue_variance_usd": round(rev_var, 2),
                    "revenue_variance_pct": round(rev_var_pct, 2) if pd.notna(rev_var_pct) else np.nan,
                    "revenue_status": "Favorable" if rev_var >= 0 else "Unfavorable",
                    "budget_operating_income": round(budget_opinc, 2),
                    "actual_operating_income": round(actual_opinc, 2) if pd.notna(actual_opinc) else np.nan,
                    "opinc_variance_usd": round(opinc_var, 2) if pd.notna(opinc_var) else np.nan,
                    "opinc_variance_pct": round(opinc_var_pct, 2) if pd.notna(opinc_var_pct) else np.nan,
                    "budget_fcf": round(budget_fcf, 2),
                    "actual_fcf": round(actual_fcf, 2) if pd.notna(actual_fcf) else np.nan,
                    "fcf_variance_usd": round(fcf_var, 2) if pd.notna(fcf_var) else np.nan,
                }
            )

        if rev_errs:
            arr = np.array(rev_errs, dtype=float)
            accuracy_rows.append(
                {
                    "ticker": ticker,
                    "eval_quarters": len(arr),
                    "revenue_mae_usd": round(float(np.mean(np.abs(arr))), 2),
                    "revenue_rmse_usd": round(float(np.sqrt(np.mean(arr ** 2))), 2),
                    "revenue_mape_pct": round(float(np.mean(rev_pct_errs)), 2) if rev_pct_errs else np.nan,
                    "revenue_bias_usd": round(float(np.mean(arr)), 2),
                    "opinc_mae_usd": round(float(np.mean(np.abs(opinc_errs))), 2) if opinc_errs else np.nan,
                }
            )

        # 4. 2D Sensitivity Grid (Next-4-Quarter Annualized Operating Income & FCF)
        ttm_rev = float(last_4["revenue"].sum())
        base_g = drivers["base_rev_growth_pct"] / 100.0
        base_om = drivers["operating_margin_pct"] / 100.0
        base_capex_i = drivers["capex_intensity_pct"] / 100.0
        ocf_to_opinc = drivers["ocf_margin_pct"] / max(1.0, drivers["operating_margin_pct"])

        for g_shock in (-5.0, -2.5, 0.0, 2.5, 5.0):
            for om_shock in (-2.0, -1.0, 0.0, 1.0, 2.0):
                g_eff = base_g + g_shock / 100.0
                om_eff = max(0.01, base_om + om_shock / 100.0)
                fwd_rev = ttm_rev * (1.0 + g_eff)
                fwd_opinc = fwd_rev * om_eff
                fwd_fcf = fwd_opinc * ocf_to_opinc - fwd_rev * base_capex_i
                sensitivity_rows.append(
                    {
                        "ticker": ticker,
                        "rev_growth_shock_pp": g_shock,
                        "op_margin_shock_pp": om_shock,
                        "effective_rev_growth_pct": round(g_eff * 100.0, 2),
                        "effective_op_margin_pct": round(om_eff * 100.0, 2),
                        "projected_annual_revenue": round(fwd_rev, 2),
                        "projected_annual_opinc": round(fwd_opinc, 2),
                        "projected_annual_fcf": round(fwd_fcf, 2),
                    }
                )

    return (
        pd.DataFrame(rolling_rows),
        pd.DataFrame(variance_rows),
        pd.DataFrame(accuracy_rows),
        pd.DataFrame(sensitivity_rows),
    )
