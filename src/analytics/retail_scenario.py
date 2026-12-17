"""Transparent, hypothetical retail finance scenario calculations."""

from __future__ import annotations

import pandas as pd


RETAIL_BASE = pd.DataFrame([
    {"category": "Body care", "base_sales": 42_000_000, "cogs_pct": 0.28, "opex": 8_000_000, "inventory": 6_000_000},
    {"category": "Fragrance", "base_sales": 31_000_000, "cogs_pct": 0.32, "opex": 6_500_000, "inventory": 5_500_000},
    {"category": "Home fragrance", "base_sales": 26_000_000, "cogs_pct": 0.35, "opex": 5_400_000, "inventory": 5_000_000},
    {"category": "Personal care", "base_sales": 18_000_000, "cogs_pct": 0.38, "opex": 4_100_000, "inventory": 3_200_000},
    {"category": "Accessories", "base_sales": 9_000_000, "cogs_pct": 0.42, "opex": 2_400_000, "inventory": 2_000_000},
])


def calculate_retail_scenario(
    base: pd.DataFrame = RETAIL_BASE,
    sales_growth_pct: float = 0.0,
    discount_pct: float = 0.0,
    cogs_pct: float | None = None,
    inventory_multiplier: float = 1.0,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Apply labeled scenario assumptions to fictional annual category inputs."""
    if sales_growth_pct <= -100 or not 0 <= discount_pct < 100 or inventory_multiplier <= 0:
        raise ValueError("Growth must exceed -100%; discount must be in [0, 100); inventory must be positive.")
    out = base.copy()
    out["scenario_sales"] = out["base_sales"] * (1 + sales_growth_pct / 100) * (1 - discount_pct / 100)
    applied_cogs_pct = out["cogs_pct"] if cogs_pct is None else cogs_pct / 100
    out["scenario_cogs"] = out["scenario_sales"] * applied_cogs_pct
    out["gross_profit"] = out["scenario_sales"] - out["scenario_cogs"]
    out["gross_margin_pct"] = out["gross_profit"] / out["scenario_sales"] * 100
    out["scenario_inventory"] = out["inventory"] * inventory_multiplier
    out["inventory_turnover"] = out["scenario_cogs"] / out["scenario_inventory"]
    out["inventory_days"] = 365 / out["inventory_turnover"]
    out["operating_income"] = out["gross_profit"] - out["opex"]
    total_sales = float(out["scenario_sales"].sum())
    total_gp = float(out["gross_profit"].sum())
    total_opex = float(out["opex"].sum())
    totals = {
        "net_sales": total_sales,
        "cogs": float(out["scenario_cogs"].sum()),
        "gross_profit": total_gp,
        "gross_margin_pct": total_gp / total_sales * 100 if total_sales else float("nan"),
        "operating_expenses": total_opex,
        "operating_income": total_gp - total_opex,
        "inventory": float(out["scenario_inventory"].sum()),
        "inventory_turnover": float(out["scenario_cogs"].sum() / out["scenario_inventory"].sum()),
    }
    return out, totals
