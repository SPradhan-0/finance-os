"""Page 17: SEC Footnote Disclosure Extraction and Analysis."""

from __future__ import annotations

import json
import pandas as pd
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import render_page_header
from src.disclosures.ai_assistant import get_ai_config, summarize_passage_responsibly
from src.disclosures.footnotes import search_disclosures


def render() -> None:
    render_page_header(
        "SEC Footnote Disclosures",
        "Extracted 10-K and 10-Q financial statement footnotes with deterministic classification and source provenance",
        data_badge="SEC Filing Actuals",
    )

    cats = load_table("disclosure_categories")
    disclosures_all = load_table("extracted_disclosures")

    if disclosures_all.empty:
        st.warning("No extracted SEC footnote disclosures found in the database.")
        return

    c1, c2, c3, c4 = st.columns([1.1, 1.3, 0.9, 1.4])
    tickers_avail = sorted(disclosures_all["ticker"].unique().tolist())
    selected_tickers = c1.multiselect("Companies", tickers_avail, default=tickers_avail)

    cat_options = (
        dict(zip(cats["category_key"], cats["display_name"] + " (" + cats["asc_topic"] + ")"))
        if not cats.empty
        else {k: k for k in sorted(disclosures_all["category_key"].unique().tolist())}
    )
    selected_cats = c2.multiselect(
        "Accounting Categories",
        list(cat_options.keys()),
        default=[],
        format_func=lambda k: cat_options.get(k, k),
        placeholder="All categories",
    )
    forms_avail = sorted(disclosures_all["form"].unique().tolist())
    selected_forms = c3.multiselect("Filing Form", forms_avail, default=forms_avail)
    query_text = c4.text_input("Search Disclosure Text / Title", placeholder="e.g., performance obligation, ROU, Pillar Two")

    filtered = search_disclosures(
        query=query_text,
        tickers=selected_tickers or None,
        category_keys=selected_cats or None,
        forms=selected_forms or None,
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Matching Disclosures", f"{len(filtered):,}")
    m2.metric("Filings Covered", f"{filtered['accession_number'].nunique() if not filtered.empty else 0}")
    m3.metric("Companies", f"{filtered['ticker'].nunique() if not filtered.empty else 0}")
    m4.metric("Categories", f"{filtered['category_key'].nunique() if not filtered.empty else 0}")

    if filtered.empty:
        st.info("No footnote disclosures matched the selected filters.")
        return

    summary_cols = [
        "disclosure_id",
        "ticker",
        "form",
        "filing_date",
        "calendar_quarter",
        "display_name",
        "asc_topic",
        "note_number",
        "note_title",
        "word_count",
        "classification_confidence",
        "accession_number",
    ]
    avail_cols = [c for c in summary_cols if c in filtered.columns]
    st.dataframe(filtered[avail_cols], use_container_width=True, hide_index=True)

    st.download_button(
        "Download Filtered Disclosures (CSV)",
        data=filtered[avail_cols + ["filing_url"]].to_csv(index=False).encode("utf-8"),
        file_name="tickerbell_sec_footnotes.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("Inspect Original Filing Disclosure & Period Comparison")
    options = [
        f"#{int(r.disclosure_id)} | {r.ticker} {r.form} ({r.filing_date}) — {r.note_number}: {r.note_title[:60]}"
        for r in filtered.itertuples(index=False)
    ]
    sel_idx = st.selectbox("Select Disclosure Record", range(len(options)), format_func=lambda i: options[i])
    rec = filtered.iloc[sel_idx]

    col_meta, col_ai = st.columns([1.2, 1.0])
    with col_meta:
        st.markdown(
            f"**{rec['ticker']}** · Form **{rec['form']}** · Filed **{rec['filing_date']}** "
            f"(Quarter: `{rec['calendar_quarter'] or 'N/A'}`) · Accession `{rec['accession_number']}`"
        )
        st.markdown(
            f"**Category:** {rec.get('display_name', rec['category_key'])} (`{rec.get('asc_topic', '')}`) · "
            f"**Method:** `{rec['classification_method']}` (Confidence: `{rec['classification_confidence']:.2f}`)"
        )
        st.markdown(f"[Open original SEC EDGAR filing]({rec['filing_url']})")
        try:
            kws = json.loads(str(rec["matched_keywords_json"]))
        except Exception:
            kws = []
        if kws:
            st.caption(f"Deterministic matched signals: {', '.join(kws)}")

    with col_ai:
        ai_cfg = get_ai_config()
        preview = summarize_passage_responsibly(
            ticker=str(rec["ticker"]),
            form=str(rec["form"]),
            accession_number=str(rec["accession_number"]),
            filing_url=str(rec["filing_url"]),
            task_label=f"Summarize {rec.get('display_name', rec['category_key'])} disclosure",
            source_passage=str(rec["raw_text"]),
        )
        label = "AI Summary (Unverified — Human Review Required)" if preview["ai_used"] else "Deterministic Extractive Preview"
        st.info(
            f"**{label}** (External AI configured: `{ai_cfg.enabled}`)\n\n{preview['summary']}\n\n"
            f"*Note: Extracted summary is an analytical aid, not an authoritative accounting conclusion.*"
        )

    with st.expander("Original SEC Filing Disclosure Text (Verbatim Extracted Passage)", expanded=True):
        st.text(str(rec["raw_text"]))

    # Quick cross-period / cross-company comparison for the same category
    same_cat = filtered[filtered["category_key"] == rec["category_key"]]
    if len(same_cat) > 1:
        with st.expander(f"Compare Across Periods / Companies for {rec.get('display_name', rec['category_key'])}"):
            comp_opts = [
                f"#{int(r.disclosure_id)} | {r.ticker} {r.form} ({r.filing_date}) — {r.note_number}: {r.note_title[:50]}"
                for r in same_cat.itertuples(index=False)
            ]
            c_idx = st.selectbox("Select Second Disclosure to Compare Side-by-Side", range(len(comp_opts)), format_func=lambda i: comp_opts[i], key="fn_compare_2")
            rec2 = same_cat.iloc[c_idx]
            left_c, right_c = st.columns(2)
            with left_c:
                st.markdown(f"**{rec['ticker']} {rec['form']} ({rec['filing_date']})** · [SEC Filing]({rec['filing_url']})")
                st.text_area("Primary Excerpt", value=str(rec["raw_text"])[:5000], height=320, disabled=True, key="fn_txt_1")
            with right_c:
                st.markdown(f"**{rec2['ticker']} {rec2['form']} ({rec2['filing_date']})** · [SEC Filing]({rec2['filing_url']})")
                st.text_area("Comparison Excerpt", value=str(rec2["raw_text"])[:5000], height=320, disabled=True, key="fn_txt_2")
