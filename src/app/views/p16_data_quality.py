"""Page 16: Data Quality and Source Management."""

from __future__ import annotations

import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import render_page_header


def render() -> None:
    render_page_header(
        "Data Quality and Source Management",
        "SEC EDGAR, FRED, and yfinance provenance, completeness audits, GAAP identity checks, and ingestion logs",
        data_badge="Audit & Provenance",
    )

    audit = load_table("data_quality_audit")
    logs = load_table("ingestion_log")
    filings = load_table("sec_filings")
    checks = load_table("gaap_reconciliation_checks")

    tab_a, tab_l, tab_f, tab_g = st.tabs(
        ["Coverage & Completeness Audit", "Ingestion Source Logs", "SEC Filings Registry", "GAAP Accounting Checks"]
    )

    with tab_a:
        if not audit.empty:
            st.dataframe(audit, use_container_width=True, hide_index=True)
    with tab_l:
        if not logs.empty:
            st.dataframe(logs, use_container_width=True, hide_index=True)
    with tab_f:
        if not filings.empty:
            ticker_f = st.selectbox("Filter Filings by Ticker", ["All"] + sorted(filings["ticker"].unique().tolist()))
            disp_f = filings if ticker_f == "All" else filings[filings["ticker"] == ticker_f]
            st.dataframe(disp_f.sort_values("filing_date", ascending=False).head(100), use_container_width=True, hide_index=True)
    with tab_g:
        if not checks.empty:
            st.dataframe(checks.sort_values(["ticker", "calendar_quarter"], ascending=[True, False]), use_container_width=True, hide_index=True)
