"""Built-in, deterministic guide to the TickerBell analysis workflows."""

from __future__ import annotations

import streamlit as st

from src.app.ui_components import render_page_header


def render(page_links: dict[str, object] | None = None) -> None:
    render_page_header(
        "App Guide", "A short route through company results, filing sources, and data checks",
        data_badge="Guide",
    )
    st.markdown(
        "Start with a company and period, then follow a result to its filing or check. "
        "The guide is built into the app and does not send questions or data to an AI service."
    )

    st.markdown("### Pick a starting point")
    starters = [
        ("Compare performance", "Choose companies, periods, and a metric. Review changes against the prior-year fiscal period.", "Financial Performance"),
        ("Check a reported figure", "Open statements and follow the XBRL tag, filing date, and SEC filing link.", "Financial Statements"),
        ("Review data quality", "See coverage, accounting checks, and exceptions that need attention.", "Data Quality"),
    ]
    columns = st.columns(3)
    for col, (heading, description, page_name) in zip(columns, starters):
        with col:
            st.markdown(f"#### {heading}")
            st.write(description)
            if page_links and page_name in page_links:
                st.page_link(page_links[page_name], label=f"Open {page_name}")

    st.markdown("### What the numbers represent")
    st.dataframe(
        [
            {"Type": "Reported", "Meaning": "Values extracted from SEC filings. Missing source values are left blank."},
            {"Type": "Calculated", "Meaning": "Ratios and comparisons calculated from reported inputs; definitions are on the relevant page."},
            {"Type": "Illustrative", "Meaning": "Retail Category Model assumptions are fictional and separate from company results."},
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("### Common questions")
    with st.expander("Why is a value or comparison blank?"):
        st.write("One or more required source inputs may be missing, or the prior-year fiscal period may not be available. Check the filing support and data-quality pages before comparing results.")
    with st.expander("What does a positive variance mean?"):
        st.write("It means the current value is higher than the comparison period. Whether that is favorable depends on the metric and the business context.")
    with st.expander("What is ROIC?"):
        st.write("Return on invested capital compares trailing 12-month NOPAT with average invested capital. Open Metric Definitions on Financial Performance for the project formula and source requirements.")
    with st.expander("Are the control checks an audit?"):
        st.write("No. They are analytical checks to help locate differences. They do not certify GAAP or SEC compliance and do not replace professional review.")

    st.markdown("### Other useful pages")
    extra_links = [
        "Company Explorer", "Ratios and Benchmarks", "SEC Footnote Disclosures",
        "MD&A Analysis", "Internal Controls & Tie-Outs", "GAAP / SEC Disclosure Checklist",
        "Peer Disclosure Benchmarking", "Retail Category Model",
    ]
    available = [(name, page_links[name]) for name in extra_links if page_links and name in page_links]
    if available:
        cols = st.columns(2)
        for idx, (name, page) in enumerate(available):
            with cols[idx % 2]:
                st.page_link(page, label=name)
