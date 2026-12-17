"""Page 3: Financial Statements."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.screens import tie_out_latest_reported_quarter
from src.analytics.statements import compute_common_size_balance, compute_common_size_income
from src.app.data_loader import load_table
from src.app.ui_components import render_page_header


def render() -> None:
    render_page_header(
        "Statements",
        "Income statement, balance sheet, and cash flow, with one quarter tied back to the filing",
        data_badge="Reported GAAP Actuals",
    )

    std_q = load_table("standardized_financials")
    std_a = load_table("annual_financials")
    checks = load_table("gaap_reconciliation_checks")
    facts = load_table("raw_xbrl_facts")

    if std_q.empty:
        st.warning("Standardized statements unavailable.")
        return

    c1, c2, c3 = st.columns(3)
    ticker = c1.selectbox("Company", sorted(std_q["ticker"].unique().tolist()), index=_default_ticker_index(std_q))
    freq = c2.radio("Frequency", ["Quarterly (Aligned)", "Annual (10-K)"], horizontal=True)
    common_size = c3.checkbox("Show Common-Size (%)", value=False)

    df = std_q[std_q["ticker"] == ticker].sort_values("calendar_quarter", ascending=False) if "Quarterly" in freq else std_a[std_a["ticker"] == ticker].sort_values("period_end_date", ascending=False)
    period_col = "calendar_quarter" if "Quarterly" in freq else "fiscal_year"

    _render_filing_tie_out("PG", std_q, facts)

    tab_is, tab_bs, tab_cf, tab_chk = st.tabs(["Income Statement", "Balance Sheet", "Cash Flow Statement", "Identity checks"])

    with tab_is:
        is_cols = ["revenue", "cost_of_revenue", "gross_profit", "rd_expense", "sga_expense", "operating_income", "interest_expense", "pretax_income", "income_tax", "net_income", "eps_diluted"]
        if common_size:
            cs = compute_common_size_income(df)
            pct_cols = [f"{c}_pct_rev" for c in is_cols if f"{c}_pct_rev" in cs.columns]
            st.dataframe(cs[[period_col, "period_end_date"] + pct_cols].round(2), use_container_width=True, hide_index=True)
        else:
            disp = df[[period_col, "period_end_date"] + [c for c in is_cols if c in df.columns]].copy()
            for c in is_cols:
                if c in disp.columns and c != "eps_diluted":
                    disp[c] = (disp[c] / 1e6).round(1)
            st.caption("Values in USD Millions (except EPS).")
            st.dataframe(disp, use_container_width=True, hide_index=True)

    with tab_bs:
        bs_cols = ["cash_and_equivalents", "short_term_investments", "accounts_receivable", "inventory", "current_assets", "ppe_net", "goodwill", "total_assets", "accounts_payable", "short_term_debt", "current_liabilities", "long_term_debt", "total_liabilities", "stockholders_equity"]
        if common_size:
            csb = compute_common_size_balance(df)
            pct_cols = [f"{c}_pct_assets" for c in bs_cols if f"{c}_pct_assets" in csb.columns]
            st.dataframe(csb[[period_col, "period_end_date"] + pct_cols].round(2), use_container_width=True, hide_index=True)
        else:
            disp = df[[period_col, "period_end_date"] + [c for c in bs_cols if c in df.columns]].copy()
            for c in bs_cols:
                if c in disp.columns:
                    disp[c] = (disp[c] / 1e6).round(1)
            st.caption("Values in USD Millions.")
            st.dataframe(disp, use_container_width=True, hide_index=True)

    with tab_cf:
        cf_cols = ["operating_cash_flow", "capex", "investing_cash_flow", "financing_cash_flow", "dividends_paid", "share_repurchases", "depreciation_amortization", "stock_based_compensation"]
        disp = df[[period_col, "period_end_date"] + [c for c in cf_cols if c in df.columns]].copy()
        for c in cf_cols:
            if c in disp.columns:
                disp[c] = (disp[c] / 1e6).round(1)
        st.caption("Values in USD Millions.")
        st.dataframe(disp, use_container_width=True, hide_index=True)

    with tab_chk:
        st.caption(
            "These rows check arithmetic inside the standardized table: gross profit against revenue minus cost, "
            "and assets against liabilities plus equity. They are not a second look at the filing. The tie-out above is."
        )
        if not checks.empty:
            c_sub = checks[checks["ticker"] == ticker].sort_values("calendar_quarter", ascending=False)
            st.dataframe(c_sub.round(4), use_container_width=True, hide_index=True)


def _default_ticker_index(std_q) -> int:
    tickers = sorted(std_q["ticker"].unique().tolist())
    return tickers.index("PG") if "PG" in tickers else 0


def _render_filing_tie_out(ticker: str, standardized, facts) -> None:
    """Show the latest reported quarter beside the XBRL fact it came from."""
    st.markdown("#### P&G filing reconciliation")
    if facts.empty:
        st.info("Raw XBRL facts are not in the database, so this page cannot show a filing tie-out.")
        return
    tied = tie_out_latest_reported_quarter(standardized, facts, ticker)
    if tied.empty:
        st.info("No quarterly XBRL fact matched P&G's latest reported period.")
        return

    head = tied.iloc[0]
    url = head["filing_url"]
    st.markdown(
        f"**{ticker}** quarter ended **{head['period_end_date']}** "
        f"({head['form']} {head['fiscal_period']}, filed {head['filed']}, accession `{head['accession']}`). "
        "The three rows below are revenue, operating income, and operating cash flow in the filing and SQLite."
    )
    if url:
        st.markdown(f"[Open the SEC filing index]({url})")

    show = tied.copy()
    for col in ("standardized_usd", "xbrl_usd", "diff_usd"):
        show[col] = (show[col] / 1e6).round(2)
    show = show.rename(
        columns={
            "line_item": "Line",
            "standardized_usd": "In the database ($M)",
            "xbrl_usd": "XBRL fact ($M)",
            "diff_usd": "Difference ($M)",
            "xbrl_tag": "Tag",
            "duration_days": "Duration (days)",
            "filing_match": "Filing selection",
        }
    )
    st.dataframe(
        show[["Line", "In the database ($M)", "XBRL fact ($M)", "Difference ($M)", "Tag", "Duration (days)", "Filing selection"]],
        use_container_width=True,
        hide_index=True,
    )
    max_diff = float(tied["diff_usd"].abs().max())
    same_filing = tied["filing_match"].eq("Same filing date and form").all()
    if max_diff < 1 and same_filing:
        st.caption("All three values match the selected filing to the dollar. These are reported quarterly facts, not derived Q4 values.")
    elif not same_filing:
        st.caption("At least one row has no fact from the standardized row's filing, so the closest available filing fact is shown and labeled.")
    else:
        st.caption("A non-zero difference remains within the selected filing. Read the tag and period before quoting the database value.")
