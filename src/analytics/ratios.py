"""Comprehensive financial ratios, growth metrics, DuPont, cash conversion, and accruals."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    """Divide numerator by denominator safely, returning NaN where denominator is zero or NaN."""
    den_clean = den.replace(0, np.nan)
    return num / den_clean


def compute_financial_ratios(panel_df: pd.DataFrame) -> pd.DataFrame:
    """Compute full suite of GAAP-validated ratios, TTM metrics, DuPont, and earnings quality."""
    if panel_df.empty:
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    for ticker, grp in panel_df.groupby("ticker", sort=False):
        g = grp.sort_values("calendar_quarter").reset_index(drop=True).copy()

        # Core derived cash flow & EBITDA
        capex_clean = g["capex"].fillna(0.0) if "capex" in g.columns else 0.0
        g["free_cash_flow"] = np.where(
            g["operating_cash_flow"].notna(),
            g["operating_cash_flow"] - capex_clean,
            np.nan,
        )
        da_clean = g["depreciation_amortization"].fillna(0.0) if "depreciation_amortization" in g.columns else 0.0
        g["ebitda"] = np.where(
            g["operating_income"].notna(),
            g["operating_income"] + da_clean,
            np.nan,
        )

        # Growth rates (YoY = 4 quarters, QoQ = 1 quarter)
        g["revenue_yoy_pct"] = g["revenue"].pct_change(4) * 100.0
        g["revenue_qoq_pct"] = g["revenue"].pct_change(1) * 100.0
        g["operating_income_yoy_pct"] = g["operating_income"].pct_change(4) * 100.0
        g["net_income_yoy_pct"] = g["net_income"].pct_change(4) * 100.0
        g["ocf_yoy_pct"] = g["operating_cash_flow"].pct_change(4) * 100.0

        # Margins (%)
        g["gross_margin_pct"] = _safe_div(g["gross_profit"], g["revenue"]) * 100.0
        g["operating_margin_pct"] = _safe_div(g["operating_income"], g["revenue"]) * 100.0
        g["net_margin_pct"] = _safe_div(g["net_income"], g["revenue"]) * 100.0
        g["ebitda_margin_pct"] = _safe_div(g["ebitda"], g["revenue"]) * 100.0
        g["fcf_margin_pct"] = _safe_div(g["free_cash_flow"], g["revenue"]) * 100.0

        # Working capital & liquidity
        g["working_capital"] = g["current_assets"] - g["current_liabilities"]
        g["current_ratio"] = _safe_div(g["current_assets"], g["current_liabilities"])

        inv_clean = g["inventory"].fillna(0.0) if "inventory" in g.columns else 0.0
        g["quick_ratio"] = _safe_div(g["current_assets"] - inv_clean, g["current_liabilities"])

        # Debt & leverage
        st_debt = g["short_term_debt"] if "short_term_debt" in g.columns else pd.Series(np.nan, index=g.index)
        lt_debt = g["long_term_debt"] if "long_term_debt" in g.columns else pd.Series(np.nan, index=g.index)
        has_any_debt = st_debt.notna() | lt_debt.notna()
        g["total_debt"] = np.where(has_any_debt, st_debt.fillna(0.0) + lt_debt.fillna(0.0), np.nan)

        cash_total = g["cash_and_equivalents"].fillna(0.0) + g["short_term_investments"].fillna(0.0)
        g["cash_and_st_investments"] = np.where(
            g["cash_and_equivalents"].notna(), cash_total, np.nan
        )
        g["net_debt"] = g["total_debt"] - g["cash_and_st_investments"]

        pos_equity = g["stockholders_equity"].where(g["stockholders_equity"] > 0, np.nan)
        g["debt_to_equity"] = _safe_div(g["total_debt"], pos_equity)
        g["debt_to_assets"] = _safe_div(g["total_debt"], g["total_assets"])

        # TTM (4-quarter rolling sums) for annualized capital efficiency & leverage
        g["revenue_ttm"] = g["revenue"].rolling(4, min_periods=4).sum()
        g["cost_of_revenue_ttm"] = g["cost_of_revenue"].rolling(4, min_periods=4).sum()
        g["operating_income_ttm"] = g["operating_income"].rolling(4, min_periods=4).sum()
        g["net_income_ttm"] = g["net_income"].rolling(4, min_periods=4).sum()
        g["ebitda_ttm"] = g["ebitda"].rolling(4, min_periods=4).sum()
        g["ocf_ttm"] = g["operating_cash_flow"].rolling(4, min_periods=4).sum()
        g["fcf_ttm"] = g["free_cash_flow"].rolling(4, min_periods=4).sum()

        g["net_debt_to_ebitda"] = _safe_div(g["net_debt"], g["ebitda_ttm"])

        # Average balance sheet denominators over trailing 4 quarters
        avg_assets = g["total_assets"].rolling(4, min_periods=2).mean()
        avg_equity = pos_equity.rolling(4, min_periods=2).mean()

        g["roa_pct"] = _safe_div(g["net_income_ttm"], avg_assets) * 100.0
        g["roe_pct"] = _safe_div(g["net_income_ttm"], avg_equity) * 100.0

        # ROIC = NOPAT_TTM / Avg Invested Capital
        eff_tax = _safe_div(g["income_tax"], g["pretax_income"]).clip(lower=0.0, upper=0.50).fillna(0.21)
        nopat_ttm = g["operating_income_ttm"] * (1.0 - eff_tax)
        invested_cap = g["total_debt"].fillna(0.0) + g["stockholders_equity"] - g["cash_and_equivalents"].fillna(0.0)
        invested_cap = invested_cap.where(invested_cap > 0, np.nan)
        avg_invested_cap = invested_cap.rolling(4, min_periods=2).mean()
        g["roic_pct"] = _safe_div(nopat_ttm, avg_invested_cap) * 100.0

        # 3-Step DuPont Decomposition (TTM)
        g["dupont_net_margin"] = _safe_div(g["net_income_ttm"], g["revenue_ttm"])
        g["dupont_asset_turnover"] = _safe_div(g["revenue_ttm"], avg_assets)
        g["dupont_equity_multiplier"] = _safe_div(avg_assets, avg_equity)
        g["dupont_roe_pct"] = (
            g["dupont_net_margin"] * g["dupont_asset_turnover"] * g["dupont_equity_multiplier"] * 100.0
        )
        g["dupont_identity_err_pct"] = (g["dupont_roe_pct"] - g["roe_pct"]).abs()
        dp_evaluable = g["dupont_identity_err_pct"].notna()
        # Missing periods/denominators are not successful validations. Keep a numeric
        # compatibility flag for existing controls and an explicit human-readable status.
        g["dupont_reconciled"] = np.nan
        g.loc[dp_evaluable, "dupont_reconciled"] = (
            g.loc[dp_evaluable, "dupont_identity_err_pct"] < 1e-4
        ).astype(int)
        g["dupont_check_status"] = np.select(
            [~dp_evaluable, g["dupont_identity_err_pct"] < 1e-4],
            ["INSUFFICIENT DATA", "PASS"],
            default="FAIL",
        )

        # Cash Conversion & Working Capital Efficiency
        g["ocf_to_net_income"] = _safe_div(g["ocf_ttm"], g["net_income_ttm"].where(g["net_income_ttm"] > 0, np.nan))
        g["fcf_conversion_pct"] = _safe_div(g["fcf_ttm"], g["net_income_ttm"].where(g["net_income_ttm"] > 0, np.nan)) * 100.0

        g["dso_days"] = _safe_div(g["accounts_receivable"], g["revenue_ttm"]) * 365.0
        g["dio_days"] = _safe_div(g["inventory"].fillna(0.0), g["cost_of_revenue_ttm"]) * 365.0
        g["dpo_days"] = _safe_div(g["accounts_payable"], g["cost_of_revenue_ttm"]) * 365.0
        g["cash_conversion_cycle_days"] = g["dso_days"] + g["dio_days"].fillna(0.0) - g["dpo_days"]

        # CapEx Intensity, SBC Intensity, and Accruals Earnings Quality
        g["capex_intensity_pct"] = _safe_div(g["capex"], g["revenue"]) * 100.0
        g["sbc_pct_revenue"] = _safe_div(g["stock_based_compensation"], g["revenue"]) * 100.0
        g["rd_pct_revenue"] = _safe_div(g["rd_expense"], g["revenue"]) * 100.0
        g["sga_pct_revenue"] = _safe_div(g["sga_expense"], g["revenue"]) * 100.0

        g["total_accruals_ttm"] = g["net_income_ttm"] - g["ocf_ttm"]
        g["accruals_ratio"] = _safe_div(g["total_accruals_ttm"], avg_assets)

        # Validation flags against GAAP totals
        gp_err = _safe_div((g["revenue"] - g["cost_of_revenue"] - g["gross_profit"]).abs(), g["revenue"])
        bs_err = _safe_div((g["total_assets"] - (g["total_liabilities"] + g["stockholders_equity"])).abs(), g["total_assets"])
        g["gaap_gp_reconciled"] = (gp_err.isna() | (gp_err < 0.02)).astype(int)
        g["gaap_bs_reconciled"] = (bs_err.isna() | (bs_err < 0.02)).astype(int)

        frames.append(g)

    out = pd.concat(frames, ignore_index=True)

    # Select metadata + computed ratio columns cleanly
    keep_cols = [
        "ticker",
        "company_name",
        "sector",
        "calendar_year",
        "calendar_quarter",
        "period_end_date",
        "period_type",
        "revenue",
        "gross_profit",
        "operating_income",
        "net_income",
        "ebitda",
        "operating_cash_flow",
        "capex",
        "free_cash_flow",
        "working_capital",
        "total_debt",
        "net_debt",
        "revenue_yoy_pct",
        "revenue_qoq_pct",
        "operating_income_yoy_pct",
        "net_income_yoy_pct",
        "ocf_yoy_pct",
        "gross_margin_pct",
        "operating_margin_pct",
        "net_margin_pct",
        "ebitda_margin_pct",
        "fcf_margin_pct",
        "current_ratio",
        "quick_ratio",
        "debt_to_equity",
        "debt_to_assets",
        "net_debt_to_ebitda",
        "roa_pct",
        "roe_pct",
        "roic_pct",
        "dupont_net_margin",
        "dupont_asset_turnover",
        "dupont_equity_multiplier",
        "dupont_roe_pct",
        "dupont_identity_err_pct",
        "ocf_to_net_income",
        "fcf_conversion_pct",
        "dso_days",
        "dio_days",
        "dpo_days",
        "cash_conversion_cycle_days",
        "capex_intensity_pct",
        "sbc_pct_revenue",
        "rd_pct_revenue",
        "sga_pct_revenue",
        "total_accruals_ttm",
        "accruals_ratio",
        "gaap_gp_reconciled",
        "gaap_bs_reconciled",
        "dupont_reconciled",
        "dupont_check_status",
    ]
    existing = [c for c in keep_cols if c in out.columns]
    return out[existing]
