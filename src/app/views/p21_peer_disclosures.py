"""Page 21: Peer Disclosure Benchmarking Across TickerBell Constituents."""

from __future__ import annotations

import json
import pandas as pd
import streamlit as st

from src.app.data_loader import format_billions, load_table
from src.app.ui_components import render_page_header
from src.disclosures.benchmarking import compare_peers_on_topic


def render() -> None:
    render_page_header(
        "Peer Disclosure Benchmarking",
        "Cross-company and multi-period comparison of accounting policies, quantitative disclosures, and language shifts",
        data_badge="Peer SEC Filings",
    )

    cats = load_table("disclosure_categories")
    comps = load_table("companies")
    if cats.empty or comps.empty:
        st.warning("Disclosure categories or company metadata unavailable.")
        return

    c1, c2, c3 = st.columns([1.4, 0.8, 1.5])
    cat_map = dict(zip(cats["category_key"], cats["display_name"] + " (" + cats["asc_topic"] + ")"))
    sel_cat = c1.selectbox(
        "Accounting Topic",
        cats.sort_values("sort_order")["category_key"].tolist(),
        format_func=lambda k: cat_map.get(k, k),
    )
    sel_form = c2.selectbox("Filing Form", ["10-K", "10-Q"])
    all_tickers = sorted(comps["ticker"].tolist())
    sel_tickers = c3.multiselect("Compare Companies", all_tickers, default=all_tickers)

    latest_only = st.checkbox("Show Latest Filing per Company (uncheck to inspect historical filings)", value=True)
    result = compare_peers_on_topic(
        category_key=sel_cat,
        tickers=sel_tickers or all_tickers,
        form=sel_form,
        latest_only=latest_only,
    )

    st.info(result["disclaimer"])

    peer_tbl = result["peer_table"]
    if peer_tbl.empty:
        st.warning("No peer disclosure comparison records matched the selected topic and form.")
        return

    rows_summary: list[dict] = []
    for r in peer_tbl.itertuples(index=False):
        try:
            q = json.loads(r.quantitative_highlights_json)
        except Exception:
            q = {}
        db_val = q.get("db_metric_value")
        db_lbl = q.get("db_metric_label", "")
        db_str = (
            f"{db_lbl}: ${db_val:.2f}"
            if db_lbl == "Diluted EPS" and db_val is not None
            else (f"{db_lbl}: {format_billions(db_val)}" if db_val is not None else "—")
        )
        mentions = ", ".join(q.get("dollar_mentions", [])[:3] + q.get("percent_mentions", [])[:2]) or "—"
        sim_str = f"{r.yoy_language_similarity:.1%}" if pd.notna(r.yoy_language_similarity) else "N/A"
        rows_summary.append(
            {
                "Ticker": r.ticker,
                "Form": r.form,
                "Filing Date": r.filing_date,
                "Policy Summary": r.policy_summary,
                "Timing / Terms": r.timing_or_terms,
                "DB Context": db_str,
                "Extracted Figures": mentions,
                "YoY Similarity": sim_str,
                "YoY Language Change": r.yoy_change_summary,
                "SEC Filing": r.filing_url,
            }
        )
    summary_df = pd.DataFrame(rows_summary)
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    st.download_button(
        "Download Peer Comparison Report (CSV)",
        data=summary_df.to_csv(index=False).encode("utf-8"),
        file_name=f"tickerbell_peer_{sel_cat}_{sel_form}.csv",
        mime="text/csv",
    )

    col_l, col_r = st.columns([1.1, 1.0])
    with col_l:
        st.subheader("Similarities & Manual Review Notes")
        themes = result["common_themes"]
        st.markdown(f"**Shared Accounting Concepts:** {', '.join(themes) if themes else 'None identified across >=50% of peers'}")
        diffs = result["unique_or_missing_notes"]
        if diffs:
            for d in diffs:
                st.markdown(f"- {d}")
        else:
            st.caption("No peer-unique or missing-category flags raised.")

    with col_r:
        st.subheader("Concept Overlap Matrix (Jaccard)")
        sim_mat = result["similarity_matrix"]
        if not sim_mat.empty:
            st.dataframe(sim_mat, use_container_width=True)

    st.divider()
    st.subheader("Original Peer Disclosures (Verbatim Excerpts)")
    for r in peer_tbl.itertuples(index=False):
        with st.expander(f"{r.ticker} · {r.form} ({r.filing_date}) · Accession {r.accession_number}"):
            st.markdown(f"[Open original SEC EDGAR filing]({r.filing_url})")
            st.text(str(r.excerpt_text))
