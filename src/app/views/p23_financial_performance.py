"""Company-level financial performance dashboard and historical actual variances."""

from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics.performance import historical_variances
from src.app.data_loader import load_table
from src.app.ui_components import apply_plotly_theme, render_page_header


AMOUNT_METRICS = {
    "revenue": "Revenue", "gross_profit": "Gross profit", "operating_income": "Operating income",
    "net_income": "Net income", "free_cash_flow": "Free cash flow",
}


def render() -> None:
    render_page_header(
        "Financial Performance", "Reported results, peer trends, and prior-year comparisons",
        data_badge="Reported and calculated financials",
    )
    quarterly = load_table("standardized_financials")
    annual = load_table("annual_financials")
    ratios = load_table("financial_ratios")
    companies = load_table("companies")
    filings = load_table("sec_filings")
    if quarterly.empty:
        st.warning("Standardized financial data is unavailable.")
        return

    annual_view = st.radio("Reporting period", ["Quarterly", "Annual"], horizontal=True)
    labels = {**AMOUNT_METRICS, "revenue_yoy_pct": "Revenue growth", "gross_margin_pct": "Gross margin", "operating_margin_pct": "Operating margin", "roic_pct": "ROIC", "roe_pct": "ROE"}
    metric = st.selectbox("Metric", list(labels), format_func=lambda key: labels[key])
    ticker_options = sorted(quarterly["ticker"].dropna().unique().tolist())
    selected = st.multiselect("Companies", ticker_options, default=ticker_options[:3])

    source = annual.copy() if annual_view == "Annual" else quarterly.copy()
    source["period_end_date"] = pd.to_datetime(source["period_end_date"], errors="coerce")
    if annual_view == "Annual" and not filings.empty:
        annual_filings = filings[filings["form"].eq("10-K")].copy()
        annual_filings["report_date"] = pd.to_datetime(annual_filings["report_date"], errors="coerce")
        annual_filings["filing_date"] = pd.to_datetime(annual_filings["filing_date"], errors="coerce")
        annual_filings = annual_filings.sort_values("filing_date").drop_duplicates(["ticker", "report_date"], keep="last")
        source = source.merge(
            annual_filings[["ticker", "report_date", "filing_date", "form"]],
            left_on=["ticker", "period_end_date"], right_on=["ticker", "report_date"], how="left",
        ).drop(columns=["report_date"])
        source = source.rename(columns={"filing_date": "filed_date", "form": "source_form"})
    if metric == "free_cash_flow" and "free_cash_flow" not in source and {"operating_cash_flow", "capex"}.issubset(source.columns):
        source[metric] = source["operating_cash_flow"] - source["capex"]
    if metric.endswith("_pct"):
        ratios = ratios.copy()
        ratios["period_end_date"] = pd.to_datetime(ratios["period_end_date"], errors="coerce")
        ratio_cols = ["ticker", "period_end_date", metric]
        source = source.merge(
            ratios[ratio_cols].drop_duplicates(["ticker", "period_end_date"]),
            on=["ticker", "period_end_date"], how="left", suffixes=("", "_ratio"),
        )
    source = source[source["ticker"].isin(selected)].sort_values("period_end_date")

    if selected and metric in source.columns and source[metric].notna().any():
        chart_source = source.copy()
        if metric in AMOUNT_METRICS:
            chart_source[metric] = chart_source[metric] / 1e9
        fig = px.line(chart_source, x="period_end_date", y=metric, color="ticker", markers=True)
        apply_plotly_theme(fig, f"{annual_view} {labels[metric]} trend", "Percent" if metric.endswith("_pct") else "USD billions" if metric in AMOUNT_METRICS else "Percent")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Choose at least one company with data for this metric.")

    table = source.copy()
    for col in AMOUNT_METRICS:
        if col in table:
            table[col] = table[col] / 1e6
    display_cols = [c for c in ["ticker", "company_name", "fiscal_year", "calendar_quarter", "period_end_date", "filed_date", "source_form", *AMOUNT_METRICS] if c in table]
    display_cols += [c for c in ["revenue_yoy_pct", "gross_margin_pct", "operating_margin_pct", "roic_pct", "roe_pct"] if c in table and c not in display_cols]
    st.caption("Amounts are USD millions. Quarterly rows show one quarter; annual rows follow each company’s fiscal year.")
    st.dataframe(table[display_cols].sort_values(["ticker", "period_end_date"], ascending=[True, False]), use_container_width=True, hide_index=True)

    with st.expander("Metric definitions"):
        st.markdown(
            "Gross and operating margin = gross profit or operating income ÷ revenue. ROE = trailing 12-month net "
            "income ÷ average equity. ROIC = trailing 12-month NOPAT ÷ average invested capital. Free cash flow = "
            "operating cash flow − capital expenditures. Metrics are blank when required inputs are missing."
        )
        st.caption("Reported inputs come from SEC Company Facts. Derived values use the formulas above.")

    st.markdown("### Filing support")
    if annual_view == "Quarterly" and selected:
        source_rows = quarterly[quarterly["ticker"].isin(selected)].sort_values("period_end_date", ascending=False).groupby("ticker").head(1)
        cik_by_ticker = companies.set_index("ticker")["cik"] if "cik" in companies else pd.Series(dtype=str)
        for _, row in source_rows.iterrows():
            filed_date = str(row.get("filed_date", ""))[:10]
            matches = filings[(filings["ticker"].eq(row["ticker"])) & (filings["filing_date"].astype(str).str[:10].eq(filed_date))]
            source_url = ""
            if not matches.empty:
                filing = matches.sort_values("filing_date").iloc[-1]
                accession = str(filing["accession_number"]).replace("-", "")
                document = filing.get("primary_document")
                cik = row.get("cik", cik_by_ticker.get(row["ticker"]))
                if pd.notna(document) and accession and pd.notna(cik):
                    source_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/{document}"
            try:
                provenance = json.loads(row.get("tag_provenance_json") or "{}")
            except (TypeError, ValueError):
                provenance = {}
            st.markdown(f"**{row['ticker']} · {row['calendar_quarter']} · filed {filed_date or 'unknown'}** · {row.get('source_form', 'filing type unavailable')}")
            if source_url:
                st.markdown(f"[Open SEC filing]({source_url})")
            _render_tag_table(provenance)
    elif selected:
        source_rows = annual[annual["ticker"].isin(selected)].copy()
        source_rows["period_end_date"] = pd.to_datetime(source_rows["period_end_date"], errors="coerce")
        source_rows = source_rows.sort_values("period_end_date", ascending=False).groupby("ticker").head(1)
        for _, row in source_rows.iterrows():
            matches = filings[
                filings["ticker"].eq(row["ticker"])
                & filings["form"].eq("10-K")
                & pd.to_datetime(filings["report_date"], errors="coerce").eq(row["period_end_date"])
            ]
            filing_link = ""
            if not matches.empty:
                filing = matches.sort_values("filing_date").iloc[-1]
                accession = str(filing["accession_number"]).replace("-", "")
                document = filing.get("primary_document")
                if pd.notna(document) and accession and pd.notna(row.get("cik")):
                    filing_link = f"https://www.sec.gov/Archives/edgar/data/{int(row['cik'])}/{accession}/{document}"
            st.markdown(f"**{row['ticker']} · FY {row['fiscal_year']} ended {row['period_end_date'].date()}**")
            if filing_link:
                st.markdown(f"[Open annual SEC filing]({filing_link})")
            else:
                st.caption("No matching 10-K report-date record was found in the local filing registry.")
            aligned = quarterly[
                quarterly["ticker"].eq(row["ticker"])
                & pd.to_datetime(quarterly["period_end_date"], errors="coerce").eq(row["period_end_date"])
            ]
            if not aligned.empty:
                try:
                    provenance = json.loads(aligned.iloc[-1].get("tag_provenance_json") or "{}")
                except (TypeError, ValueError):
                    provenance = {}
                _render_tag_table(provenance)

    st.markdown("### Prior-year comparison")
    st.caption("Reported actuals compared with the matching prior-year fiscal period. Higher values can have different implications by metric.")
    if not selected:
        st.info("Select a company above to view its historical comparison.")
        return
    variance_ticker = st.selectbox("Company for variance", selected)
    variance_period = st.selectbox("Comparison basis", ["Quarterly", "Year-to-date", "Annual"])
    company_meta = companies.set_index("ticker")["fiscal_year_end_month"]
    q = quarterly.copy()
    q["fiscal_year_end_month"] = q["ticker"].map(company_meta)
    result = historical_variances(q, annual, variance_ticker, variance_period)
    if result.empty:
        st.info("No prior-year period is available for this comparison.")
    else:
        period_source = annual if variance_period == "Annual" else quarterly
        latest_period = period_source[period_source["ticker"].eq(variance_ticker)].sort_values("period_end_date").iloc[-1]
        st.caption(f"Current period ends {latest_period['period_end_date']}; the comparison uses the corresponding prior-year fiscal period.")
        display = result.copy()
        display["direction"] = display["variance"].map(lambda value: "Increase ↑" if pd.notna(value) and value > 0 else "Decrease ↓" if pd.notna(value) and value < 0 else "No change" if pd.notna(value) else "Unavailable")
        for col in ("current_value", "comparison_value", "variance"):
            display[col] = display[col] / 1e6
        display = display.rename(columns={"metric": "Metric", "current_value": "Current ($M)", "comparison_value": "Prior year ($M)", "variance": "Change ($M)", "variance_pct": "Change (%)", "direction": "Movement", "status": "Coverage"})
        st.dataframe(display.round(2), use_container_width=True, hide_index=True)
        st.caption("Change (%) = change ÷ |prior year|. It is blank when the prior value is zero or unavailable.")


def _render_tag_table(provenance: dict[str, str]) -> None:
    """Show mapped SEC tags as a compact filing reference table."""
    rows = []
    for line_item, detail in provenance.items():
        tag, _, basis = str(detail).partition(" (")
        rows.append({"Financial line": line_item.replace("_", " ").title(), "XBRL tag": tag, "Fact selection": basis.rstrip(")")})
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
