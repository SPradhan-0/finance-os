"""A filing-backed, standalone Robinhood financial reporting case study."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.app.ui_components import render_page_header
from src.case_study.robinhood import load_case_study


def _money(value: float | None) -> str:
    return "—" if value is None or pd.isna(value) else f"${value:,.0f}m"


def _find_passage(text: str, terms: tuple[str, ...], limit: int = 3) -> list[str]:
    paragraphs = [p.strip() for p in text.splitlines() if len(p.split()) >= 18]
    hits = []
    for paragraph in paragraphs:
        low = paragraph.lower()
        if any(term in low for term in terms) and ("increased" in low or "decreased" in low or "compared" in low or "primarily" in low or "driven" in low):
            if paragraph not in hits:
                hits.append(paragraph)
        if len(hits) >= limit:
            break
    return hits


def render() -> None:
    render_page_header(
        "Robinhood Financial Reporting Case Study",
        "A source-linked review of Robinhood’s FY2025 amended 10-K and Q3 2026 10-Q",
        data_badge="SEC filings · Separate case study",
    )
    try:
        case = load_case_study()
    except (FileNotFoundError, KeyError, ValueError) as exc:
        st.error(f"Robinhood case-study source files could not be loaded: {exc}")
        return

    annual, quarter = case["annual"], case["quarter"]
    a, q = st.columns(2)
    with a:
        st.markdown(f"**FY2025 amended 10-K** · filed {annual['filing_date']} · accession `{annual['accession_number']}`")
        st.markdown(f"[Open original filing ↗]({annual['source_url']})")
    with q:
        st.markdown(f"**Q3 2026 10-Q** · filed {quarter['filing_date']} · accession `{quarter['accession_number']}`")
        st.markdown(f"[Open original filing ↗]({quarter['source_url']})")
    st.caption("Values below are USD millions from the exact filing accessions shown. The local filing snapshot is used so the demo is reproducible; Robinhood is not added to the six-company warehouse.")
    st.success("Pinned SEC source files match the recorded SHA-256 hashes.")

    st.subheader("Revenue, expenses, and earnings")
    st.markdown("The SEC XBRL facts provide net revenue, total operating expenses, and net income. Robinhood’s statements do not present an operating income line, so this review does not derive or label one.")
    st.dataframe(case["annual_metrics"], hide_index=True, use_container_width=True)
    st.dataframe(case["quarter_metrics"], hide_index=True, use_container_width=True)
    st.caption("Quarterly and year-to-date figures come from the Q3 2026 10-Q, including its comparative 2025 periods. Share-based compensation is the cash flow statement XBRL amount.")

    st.subheader("Revenue composition and management commentary")
    st.markdown("Revenue and expense detail below is extracted from the income statement in the Q3 2026 10-Q. It shows transaction-based, net interest, and other revenue, plus the main operating expense lines.")
    statement = case["q3_income_statement"]
    rev_labels = {"Transaction-based revenues", "Net interest revenues", "Other revenues", "Total net revenues"}
    expense_labels = {"Brokerage and transaction", "Technology and development", "Operations", "Provision for credit losses", "Marketing", "General and administrative", "Total operating expenses"}
    left, right = st.columns(2)
    with left:
        st.markdown("**Revenue ($ millions)**")
        st.dataframe(statement[statement["Line item"].isin(rev_labels)], hide_index=True, use_container_width=True)
    with right:
        st.markdown("**Operating expenses ($ millions)**")
        st.dataframe(statement[statement["Line item"].isin(expense_labels)], hide_index=True, use_container_width=True)
    st.caption("Extracted directly from the filing table; the four columns compare Q3 and nine-month periods in 2025 and 2026.")
    st.markdown("**Management commentary (MD&A)**")
    passages = _find_passage(case["mda"]["10-Q"], ("transaction-based revenue", "cryptocurrency", "event contracts", "options"))
    if passages:
        for passage in passages:
            st.info(passage)
    else:
        st.warning("No matching MD&A passage was found by the local text matcher. Open the filing to review the source directly.")

    st.subheader("Footnotes to review")
    note_terms = {
        "Revenue recognition": ("revenue", "revenues"),
        "Credit losses": ("credit loss", "allowance"),
        "Investments and fair value": ("investment", "fair value"),
        "Stock-based compensation": ("stock-based compensation", "share-based compensation"),
        "Leases": ("lease", "leases"),
        "Income taxes": ("income tax", "income taxes"),
    }
    labels = list(note_terms)
    selected = st.selectbox("Disclosure topic", labels)
    cols = st.columns(2)
    for col, form, filing in zip(cols, ("10-K/A", "10-Q"), (annual, quarter)):
        with col:
            st.markdown(f"**{form} · {filing['report_period']}**")
            candidates = [n for n in case["notes"][form] if any(k in (n['note_title'] + ' ' + n['raw_text'][:250]).lower() for k in note_terms[selected])]
            if candidates:
                n = max(candidates, key=lambda item: item["word_count"])
                st.caption(f"{n['note_number']} · {n['note_title']}")
                st.text(n["raw_text"][:4200] + (" …" if len(n["raw_text"]) > 4200 else ""))
                st.caption("Text is extracted from the original filing. A difference in wording alone does not establish a change in accounting policy.")
            else:
                st.warning("No matching disclosure section was extracted; consult the source filing.")

    st.subheader("Deterministic statement checks")
    for check in case["checks"]:
        label = f"{check['status']} · {check['name']}"
        with st.expander(label, expanded=True):
            st.write(check["calculation"])
            st.write({"Expected ($m)": check["expected"], "Actual ($m)": check["actual"], "Variance ($m)": check["variance"], "Tolerance ($m)": check["tolerance"]})
    bs = case["balance_sheet"]
    st.caption(f"At {quarter['report_period']}: assets {_money(bs['assets'])}; liabilities {_money(bs['liabilities'])}; equity including noncontrolling interests {_money(bs['equity'])}.")
    cash = case["cash_bridge"]
    st.caption(f"Cash-flow bridge includes cash, cash equivalents, restricted cash, and segregated cash: beginning {_money(cash['beginning'])}; ending {_money(cash['ending'])}. Segregated/restricted customer funds are not equivalent to unrestricted corporate liquidity.")

    st.subheader("Review notes")
    st.markdown("- Q3 2026 net revenue rose year over year while net income attributable to common stockholders declined; inspect the filed expense and tax detail before attributing the change.\n- Share-based compensation is separately visible in the cash flow facts and the notes; it is not a cash payment measure.\n- The cash flow statement’s ending cash includes segregated and restricted balances; do not treat the total as freely available liquidity.\n- These are analytical observations for human review, not an accounting conclusion or compliance certification.")
