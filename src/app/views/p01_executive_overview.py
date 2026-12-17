"""Overview: the six-company panel, fiscal calendars, and a relative-value screen."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics.screens import build_relative_value
from src.app.data_loader import format_billions, format_pct, load_table
from src.app.study_copy import MONTHS
from src.app.ui_components import SECTOR_COLORS, TICKER_COLORS, apply_plotly_theme, render_page_header


def render() -> None:
    render_page_header(
        "Company overview",
        "A plain-language look at six public companies",
        data_badge="Reported GAAP Actuals",
    )

    ratios = load_table("financial_ratios")
    companies = load_table("companies")
    standardized = load_table("standardized_financials")
    prices = load_table("market_daily")

    if ratios.empty:
        st.warning("No financial ratio data found in the database.")
        return

    st.markdown(
        "Use this page to get oriented, compare company performance, and follow a number back to its source. "
        "The figures below come from reported filings and market data; forecasts live in separate sections."
    )
    st.caption(
        f"Six companies · {len(ratios):,} company-quarter observations · data through {ratios['calendar_quarter'].max()}"
    )

    with st.expander("Panel scope and fiscal calendars"):
        st.markdown(
            "P&G, Colgate, and Kimberly-Clark are branded staples; Adobe, Microsoft, and Salesforce are software. "
            "Banks and energy are excluded because their statements are not directly comparable."
        )
        if not companies.empty:
            cal = companies.copy()
            cal["Fiscal year ends"] = cal["fiscal_year_end_month"].map(lambda m: MONTHS.get(int(m), str(m)))
            st.dataframe(
                cal[["ticker", "name", "sector", "Fiscal year ends"]].rename(
                    columns={"ticker": "Ticker", "name": "Company", "sector": "Sector"}
                ),
                use_container_width=True,
                hide_index=True,
            )
        st.caption(
            "Fiscal period ends are mapped to calendar quarters using a 45-day midpoint. "
            "This aligns charts; it does not make fiscal years equivalent."
        )

    latest_q = ratios["calendar_quarter"].max()
    ttm = (
        ratios.sort_values("calendar_quarter")
        .groupby("ticker", as_index=False)
        .tail(4)
        .groupby(["ticker", "company_name", "sector"], as_index=False)
        .agg(
            ttm_revenue=("revenue", "sum"),
            ttm_opinc=("operating_income", "sum"),
            ttm_fcf=("free_cash_flow", "sum"),
            avg_op_margin=("operating_margin_pct", "mean"),
            latest_roic=("roic_pct", "last"),
        )
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Revenue across all six", format_billions(ttm["ttm_revenue"].sum()), f"Last 4 quarters · {latest_q}")
    c2.metric("Operating income across all six", format_billions(ttm["ttm_opinc"].sum()), "Last 4 quarters")
    c3.metric("Cash left after investments", format_billions(ttm["ttm_fcf"].sum()), "Last 4 quarters")

    col_left, col_right = st.columns([1.3, 1.0])
    with col_left:
        fig_rev = px.line(
            ratios.assign(revenue_b=ratios["revenue"] / 1e9),
            x="calendar_quarter",
            y="revenue_b",
            color="ticker",
            color_discrete_map=TICKER_COLORS,
            markers=False,
        )
        apply_plotly_theme(fig_rev, "Revenue over time", "Revenue ($ billions)")
        st.plotly_chart(fig_rev, use_container_width=True)

    with col_right:
        sector_margins = ratios.groupby(["calendar_quarter", "sector"], as_index=False)["operating_margin_pct"].mean()
        fig_m = px.line(
            sector_margins,
            x="calendar_quarter",
            y="operating_margin_pct",
            color="sector",
            color_discrete_map=SECTOR_COLORS,
        )
        apply_plotly_theme(fig_m, "Share of revenue remaining after operating costs", "Operating margin (%)")
        st.plotly_chart(fig_m, use_container_width=True)

    with st.expander("See the company-by-company numbers"):
        st.caption("Each row combines the latest four reported quarters. Margin and return figures are percentages.")
        st.subheader("Company comparison")
        display_ttm = ttm.copy()
        display_ttm["Revenue (last 4 quarters)"] = display_ttm["ttm_revenue"].apply(format_billions)
        display_ttm["Cash after investments"] = display_ttm["ttm_fcf"].apply(format_billions)
        display_ttm["Operating margin"] = display_ttm["avg_op_margin"].apply(format_pct)
        display_ttm["Return on invested capital"] = display_ttm["latest_roic"].apply(format_pct)
        st.dataframe(
            display_ttm[
                [
                    "ticker",
                    "company_name",
                    "sector",
                    "Revenue (last 4 quarters)",
                    "Cash after investments",
                    "Operating margin",
                    "Return on invested capital",
                ]
            ].rename(columns={"ticker": "Ticker", "company_name": "Company", "sector": "Industry group"}),
            use_container_width=True,
            hide_index=True,
        )

    screen = build_relative_value(standardized, ratios, prices)
    with st.expander("Explore the stock valuation comparison"):
        st.caption(
            "A rough comparison using share price, debt, and reported cash flow. These estimates are not price targets. "
            "EV / EBITDA compares company value with operating earnings; cash-flow yield compares cash generation with company value."
        )
        if screen.empty:
            st.info("Price or share-count data is not available for this comparison.")
        else:
            show = screen.copy()
            show["As of"] = show["price_date"].dt.strftime("%Y-%m-%d")
            show["Net debt"] = show["net_debt"].apply(format_billions)
            show["Company value"] = show["enterprise_value"].apply(format_billions)
            show["Value / operating earnings"] = show["ev_to_ebitda"].map(lambda v: f"{v:.1f}x" if pd.notna(v) else "—")
            show["Cash-flow yield"] = show["fcf_yield_pct"].apply(format_pct)
            st.dataframe(
                show[["ticker", "As of", "Net debt", "Company value", "Value / operating earnings", "Cash-flow yield", "fundamentals_quarter"]].rename(
                    columns={"ticker": "Ticker", "fundamentals_quarter": "Financial data through"}
                ),
                use_container_width=True,
                hide_index=True,
            )
            diluted = screen[screen["share_basis"] == "Diluted weighted-average shares"]["ticker"].tolist()
            if diluted:
                st.caption(
                    "Share counts for " + ", ".join(diluted) +
                    " use diluted weighted-average shares because common shares outstanding was unavailable."
                )

