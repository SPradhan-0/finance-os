"""Fictional retail category model with adjustable finance assumptions."""

from __future__ import annotations

import streamlit as st

from src.analytics.retail_scenario import RETAIL_BASE, calculate_retail_scenario
from src.app.ui_components import render_page_header, render_simulation_disclaimer


def render() -> None:
    render_page_header(
        "Retail Category Model", "Sales, margin, and inventory under different assumptions",
        data_badge="Illustrative case",
    )
    render_simulation_disclaimer("Retail case figures")
    st.warning("Illustrative case only. All figures are hypothetical; no Bath & Body Works internal data is used.")
    st.caption("Annual USD. Net sales reflect sales growth and discounts; operating expenses stay fixed in the scenario.")

    col1, col2, col3, col4 = st.columns(4)
    growth = col1.slider("Sales growth (%)", -30.0, 50.0, 0.0, 1.0)
    discount = col2.slider("Promotional discount (%)", 0.0, 40.0, 10.0, 1.0)
    cogs_pct = col3.slider("COGS as % of net sales", 20.0, 60.0, 34.0, 1.0)
    inventory = col4.slider("Inventory vs base", 0.5, 2.0, 1.0, 0.05)

    categories, total = calculate_retail_scenario(RETAIL_BASE, growth, discount, cogs_pct, inventory)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Net sales", f"${total['net_sales']/1e6:,.1f}M")
    k2.metric("Gross profit", f"${total['gross_profit']/1e6:,.1f}M")
    k3.metric("Gross margin", f"{total['gross_margin_pct']:.1f}%")
    k4.metric("Operating income", f"${total['operating_income']/1e6:,.1f}M")

    display = categories[["category", "base_sales", "scenario_sales", "scenario_cogs", "gross_profit", "gross_margin_pct", "opex", "operating_income", "scenario_inventory", "inventory_turnover", "inventory_days"]].copy()
    money_cols = ["base_sales", "scenario_sales", "scenario_cogs", "gross_profit", "opex", "operating_income", "scenario_inventory"]
    display[money_cols] = display[money_cols] / 1e6
    display = display.rename(columns={"category": "Category", "base_sales": "Base sales ($M)", "scenario_sales": "Scenario net sales ($M)", "scenario_cogs": "Scenario COGS ($M)", "gross_profit": "Gross profit ($M)", "gross_margin_pct": "Gross margin (%)", "opex": "Operating expenses ($M)", "operating_income": "Operating income ($M)", "scenario_inventory": "Inventory ($M)", "inventory_turnover": "Inventory turns (x)", "inventory_days": "Inventory days"})
    st.dataframe(display.round(1), use_container_width=True, hide_index=True)
    st.caption(f"Inventory turns = annual COGS ÷ inventory ({total['inventory_turnover']:.2f}x). Days = 365 ÷ turns. The model uses inventory balance as a proxy for average inventory.")
    st.markdown("**Scenario notes:** Discounts reduce net sales; any unit growth is captured by the sales growth assumption. Higher inventory with unchanged sales raises inventory days. Operating expenses are held fixed, so operating income is directional rather than a full store forecast.")
