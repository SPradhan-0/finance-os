"""Page 16: Data Quality and Source Management."""

from __future__ import annotations

import streamlit as st
import pandas as pd

from src.app.data_loader import load_table
from src.app.ui_components import render_page_header


def render() -> None:
    render_page_header(
        "Data Quality and Source Management",
        "Warehouse coverage, accounting checks, and filing provenance",
        data_badge="Audit & Provenance",
    )

    audit = load_table("data_quality_audit")
    logs = load_table("ingestion_log")
    filings = load_table("sec_filings")
    checks = load_table("gaap_reconciliation_checks")
    facts = load_table("raw_xbrl_facts")
    standardized = load_table("standardized_financials")
    ratios = load_table("financial_ratios")

    if not filings.empty or not facts.empty or not standardized.empty:
        metric_cols = [c for c in ["revenue", "cost_of_revenue", "gross_profit", "operating_income", "net_income", "operating_cash_flow", "capex", "total_assets", "total_liabilities", "stockholders_equity"] if c in standardized]
        missing_count = int(standardized[metric_cols].isna().sum().sum()) if metric_cols else 0
        fact_key = [c for c in ["ticker", "canonical_item", "tag", "unit", "accn", "start_date", "end_date"] if c in facts]
        duplicate_facts = int(facts.duplicated(fact_key, keep=False).sum()) if not facts.empty and fact_key else 0
        conflicting_facts = 0
        if not facts.empty and fact_key and "val" in facts:
            conflicting_facts = int((facts.groupby(fact_key, dropna=False)["val"].nunique(dropna=False) > 1).sum())
        unmapped = int(facts["canonical_item"].isna().sum()) if "canonical_item" in facts else 0
        standardized_items = int(standardized[metric_cols].notna().sum().sum()) if metric_cols else 0
        latest_filing = filings["filing_date"].max() if not filings.empty and "filing_date" in filings else "Unavailable"
        dp = ratios.get("dupont_check_status", pd.Series(dtype=str))
        dp_pass = int(dp.eq("PASS").sum())
        dp_fail = int(dp.eq("FAIL").sum())
        dp_incomplete = int(dp.eq("INSUFFICIENT DATA").sum())
        arithmetic_pass = int(checks.get("gp_valid", pd.Series(dtype=bool)).fillna(False).sum()) + int(checks.get("bs_valid", pd.Series(dtype=bool)).fillna(False).sum())
        gp_evaluable_top = checks.get("gp_calc_diff_pct", pd.Series(dtype=float)).notna()
        bs_evaluable_top = checks.get("bs_calc_diff_pct", pd.Series(dtype=float)).notna()
        arithmetic_evaluable = int(gp_evaluable_top.sum()) + int(bs_evaluable_top.sum())
        arithmetic_fail = arithmetic_evaluable - arithmetic_pass
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("SEC filings", f"{len(filings):,}")
        m2.metric("Stored XBRL facts", f"{len(facts):,}")
        m3.metric("Standardized line-item observations", f"{standardized_items:,}")
        m4.metric("Company-quarter rows", f"{len(standardized):,}")
        m5.metric("Latest filing date", str(latest_filing))
        m6, m7, m8, m9, m10 = st.columns(5)
        m6.metric("Missing selected financial cells", f"{missing_count:,}")
        m7.metric("Duplicate raw fact rows", f"{duplicate_facts:,}")
        m8.metric("Conflicting fact keys", f"{conflicting_facts:,}")
        m9.metric("Unmapped persisted facts", f"{unmapped:,}")
        m10.metric("Arithmetic checks", f"{arithmetic_pass} pass · {arithmetic_fail} fail")
        st.caption("Unmapped counts cover persisted facts only; the pipeline filters facts through its tag map. Missing-cell totals cover the selected statement lines above.")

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
            g1, g2, g3 = st.columns(3)
            gp_eval = checks.get("gp_evaluable", checks.get("gp_calc_diff_pct", pd.Series(dtype=float)).notna()).fillna(False)
            bs_eval = checks.get("bs_evaluable", checks.get("bs_calc_diff_pct", pd.Series(dtype=float)).notna()).fillna(False)
            g1.metric("Gross-profit checks passing", f"{int(checks.get('gp_valid', pd.Series(dtype=bool)).fillna(False).sum())} / {int(gp_eval.sum())}")
            g2.metric("Balance-sheet checks passing", f"{int(checks.get('bs_valid', pd.Series(dtype=bool)).fillna(False).sum())} / {int(bs_eval.sum())}")
            g3.metric("DuPont identity passing", f"{dp_pass} / {dp_pass + dp_fail}")
            st.caption(f"DuPont status: {dp_pass} passed, {dp_fail} failed, {dp_incomplete} insufficient data. Insufficient rows are excluded from the passing denominator.")
            ordered = checks.sort_values(["ticker", "calendar_quarter"], ascending=[True, False])
            st.dataframe(ordered, use_container_width=True, hide_index=True)
            failures = ordered[
                ordered.get("gp_valid", False).fillna(False).eq(False)
                | ordered.get("bs_valid", False).fillna(False).eq(False)
            ]
            if not failures.empty:
                st.markdown("#### Exceptions requiring review")
                st.caption("These rows differ from the accounting identity. Check the linked filing, period, and mapped tags before drawing a conclusion.")
                detail_rows = []
                for _, check in failures.iterrows():
                    matched = standardized[
                        standardized["ticker"].eq(check["ticker"])
                        & standardized["calendar_quarter"].eq(check["calendar_quarter"])
                    ]
                    if matched.empty:
                        continue
                    statement = matched.iloc[-1]
                    items = []
                    if not bool(check.get("gp_valid", True)):
                        revenue, cogs = statement.get("revenue"), statement.get("cost_of_revenue")
                        expected_gp = revenue - cogs if pd.notna(revenue) and pd.notna(cogs) else None
                        items.append(("Gross profit", expected_gp, statement.get("gross_profit")))
                    if not bool(check.get("bs_valid", True)):
                        liabilities, equity = statement.get("total_liabilities"), statement.get("stockholders_equity")
                        expected_bs = liabilities + equity if pd.notna(liabilities) and pd.notna(equity) else None
                        items.append(("Balance sheet", expected_bs, statement.get("total_assets")))
                    for metric, expected, actual in items:
                        filing_match = filings[
                            filings["ticker"].eq(check["ticker"])
                            & filings["filing_date"].astype(str).str[:10].eq(str(statement.get("filed_date", ""))[:10])
                        ]
                        filing_url = ""
                        if not filing_match.empty:
                            filing = filing_match.sort_values("filing_date").iloc[-1]
                            accession = str(filing.get("accession_number", "")).replace("-", "")
                            document = filing.get("primary_document")
                            cik = statement.get("cik")
                            if pd.notna(cik) and pd.notna(document) and accession:
                                filing_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/{document}"
                        detail_rows.append({
                            "Company": check["ticker"], "Period": check["calendar_quarter"], "Metric": metric,
                            "Expected": expected, "Actual": actual,
                            "Difference": actual - expected if pd.notna(expected) and pd.notna(actual) else None,
                            "Filing type": statement.get("source_form"), "Filing date": statement.get("filed_date"),
                            "Source filing": filing_url,
                            "Review cue": "Compare the reported components and period with the filing.",
                        })
                if detail_rows:
                    st.dataframe(
                        pd.DataFrame(detail_rows), use_container_width=True, hide_index=True,
                        column_config={"Source filing": st.column_config.LinkColumn("Source filing")},
                    )
            if not standardized.empty:
                st.markdown("#### Cash flow and source coverage")
                st.caption("FCF = operating cash flow − capex when both inputs are present. Filing-level revenue, operating-income, and cash-flow tie-outs are on Financial Statements and Internal Controls.")
