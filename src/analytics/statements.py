"""Financial statement preparation, common-size views, and GAAP reconciliation checks."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_common_size_income(df: pd.DataFrame) -> pd.DataFrame:
    """Return income statement lines expressed as % of revenue alongside GAAP dollars."""
    out = df.copy()
    rev = out["revenue"].replace(0, np.nan)
    for col in (
        "cost_of_revenue",
        "gross_profit",
        "rd_expense",
        "sga_expense",
        "operating_expenses",
        "operating_income",
        "interest_expense",
        "pretax_income",
        "income_tax",
        "net_income",
    ):
        if col in out.columns:
            out[f"{col}_pct_rev"] = (out[col] / rev) * 100.0
    return out


def compute_common_size_balance(df: pd.DataFrame) -> pd.DataFrame:
    """Return balance sheet lines expressed as % of total assets alongside GAAP dollars."""
    out = df.copy()
    assets = out["total_assets"].replace(0, np.nan)
    for col in (
        "cash_and_equivalents",
        "short_term_investments",
        "accounts_receivable",
        "inventory",
        "current_assets",
        "ppe_net",
        "goodwill",
        "intangible_assets",
        "accounts_payable",
        "short_term_debt",
        "current_liabilities",
        "long_term_debt",
        "total_liabilities",
        "stockholders_equity",
    ):
        if col in out.columns:
            out[f"{col}_pct_assets"] = (out[col] / assets) * 100.0
    return out


def validate_gaap_identities(df: pd.DataFrame) -> pd.DataFrame:
    """Validate accounting identities against reported GAAP totals."""
    checks = df[["ticker", "calendar_quarter", "period_end_date"]].copy()
    gp_cols = ["revenue", "cost_of_revenue", "gross_profit"]
    bs_cols = ["total_assets", "total_liabilities", "stockholders_equity"]
    gp_values = df.reindex(columns=gp_cols)
    bs_values = df.reindex(columns=bs_cols)
    checks["gp_evaluable"] = gp_values.notna().all(axis=1) & df.get("revenue", pd.Series(index=df.index, dtype=float)).ne(0)
    checks["bs_evaluable"] = bs_values.notna().all(axis=1) & df.get("total_assets", pd.Series(index=df.index, dtype=float)).ne(0)

    rev = df.get("revenue", pd.Series(index=df.index, dtype=float)).replace(0, np.nan)
    gp_diff = df.get("revenue", np.nan) - df.get("cost_of_revenue", np.nan) - df.get("gross_profit", np.nan)
    checks["gp_calc_diff_pct"] = (gp_diff.abs() / rev * 100.0).where(checks["gp_evaluable"])
    checks["gp_valid"] = checks["gp_evaluable"] & checks["gp_calc_diff_pct"].lt(2.0)

    assets = df.get("total_assets", pd.Series(index=df.index, dtype=float)).replace(0, np.nan)
    bs_diff = df.get("total_assets", np.nan) - (df.get("total_liabilities", np.nan) + df.get("stockholders_equity", np.nan))
    checks["bs_calc_diff_pct"] = (bs_diff.abs() / assets * 100.0).where(checks["bs_evaluable"])
    checks["bs_valid"] = checks["bs_evaluable"] & checks["bs_calc_diff_pct"].lt(2.0)

    checks["fcf_evaluable"] = df.reindex(columns=["operating_cash_flow", "capex"]).notna().all(axis=1)
    checks["fcf_calc_check"] = (df.get("operating_cash_flow", np.nan) - df.get("capex", np.nan)).where(checks["fcf_evaluable"])
    return checks
