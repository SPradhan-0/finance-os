"""Page 18: MD&A Extraction and Financial Performance Commentary Analysis."""

from __future__ import annotations

import json
import pandas as pd
import streamlit as st

from src.app.data_loader import format_billions, load_table
from src.app.ui_components import render_page_header
from src.disclosures.mda import MDA_TOPIC_SPECS, get_mda_comparison


def render() -> None:
    render_page_header(
        "MD&A Analysis",
        "Item 7 (10-K) and Item 2 (10-Q) commentary linked to actual reported financial results",
        data_badge="SEC MD&A + GAAP Actuals",
    )

    mda_sections = load_table("mda_sections")
    refs = load_table("mda_financial_references")
    if mda_sections.empty or refs.empty:
        st.warning("No extracted MD&A sections found in the database.")
        return

    c1, c2, c3, c4 = st.columns([1.0, 1.2, 0.9, 1.1])
    tickers = sorted(mda_sections["ticker"].unique().tolist())
    ticker = c1.selectbox("Company", tickers, index=tickers.index("PG") if "PG" in tickers else 0)

    topic_map = {s.topic: s.display_name for s in MDA_TOPIC_SPECS}
    sel_topic = c2.selectbox("Financial Topic", ["All"] + list(topic_map.keys()), format_func=lambda k: "All Topics" if k == "All" else topic_map.get(k, k))
    sel_form = c3.selectbox("Form", ["All", "10-K", "10-Q"])
    only_sig = c4.checkbox("Flag Significant Changes Only (|YoY| >= 10%)", value=False)

    comp = get_mda_comparison(
        ticker=ticker,
        topic=None if sel_topic == "All" else sel_topic,
        form=None if sel_form == "All" else sel_form,
    )
    if only_sig and not comp.empty:
        comp = comp[comp["warrants_review"]]

    if comp.empty:
        st.info("No MD&A reference records match the selected filters.")
        return

    found_cnt = int((comp["explanation_found"] == 1).sum())
    sig_cnt = int(comp["warrants_review"].sum())
    m1, m2, m3 = st.columns(3)
    m1.metric("Topic Linkages Evaluated", f"{len(comp)}")
    m2.metric("Explanatory Passages Found", f"{found_cnt} / {len(comp)}")
    m3.metric("Significant Moves (>=10% YoY)", f"{sig_cnt}")

    disp = comp[
        [
            "form",
            "filing_date",
            "calendar_quarter",
            "topic",
            "metric_name",
            "reported_value",
            "prior_value",
            "reported_yoy_pct",
            "explanation_found",
            "direction_match_status",
            "warrants_review",
        ]
    ].copy()
    disp["reported_fmt"] = disp.apply(
        lambda r: f"{r['reported_value']:.2f}%" if r["metric_name"] == "operating_margin_pct" and pd.notna(r["reported_value"])
        else (f"{r['reported_value']:.2f}x" if r["metric_name"] == "current_ratio" and pd.notna(r["reported_value"])
              else format_billions(r["reported_value"])),
        axis=1,
    )
    disp["prior_fmt"] = disp.apply(
        lambda r: f"{r['prior_value']:.2f}%" if r["metric_name"] == "operating_margin_pct" and pd.notna(r["prior_value"])
        else (f"{r['prior_value']:.2f}x" if r["metric_name"] == "current_ratio" and pd.notna(r["prior_value"])
              else format_billions(r["prior_value"])),
        axis=1,
    )
    st.dataframe(
        disp[
            [
                "form",
                "filing_date",
                "calendar_quarter",
                "topic",
                "metric_name",
                "reported_fmt",
                "prior_fmt",
                "reported_yoy_pct",
                "direction_match_status",
                "warrants_review",
            ]
        ].rename(
            columns={
                "reported_fmt": "Reported",
                "prior_fmt": "Prior Period",
                "reported_yoy_pct": "YoY Change (% / pp)",
                "direction_match_status": "Commentary Alignment",
                "warrants_review": "Significant Change Flag",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download MD&A Linkage Table (CSV)",
        data=comp.drop(columns=["ai_interpretation"], errors="ignore").to_csv(index=False).encode("utf-8"),
        file_name=f"tickerbell_mda_{ticker}.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("Side-by-Side Passage & Reported Financial Figures")
    row_opts = [
        f"{r.form} ({r.filing_date} | {r.calendar_quarter or 'Annual'}) — {topic_map.get(r.topic, r.topic)}"
        for r in comp.itertuples(index=False)
    ]
    sel_i = st.selectbox("Select MD&A Topic Linkage", range(len(row_opts)), format_func=lambda i: row_opts[i])
    chosen = comp.iloc[sel_i]

    left, right = st.columns([1.0, 1.4])
    with left:
        st.markdown(f"**Metric:** `{chosen['metric_name']}`")
        rep_str = (
            f"{chosen['reported_value']:.2f}%"
            if chosen["metric_name"] == "operating_margin_pct" and pd.notna(chosen["reported_value"])
            else (
                f"{chosen['reported_value']:.2f}x"
                if chosen["metric_name"] == "current_ratio" and pd.notna(chosen["reported_value"])
                else format_billions(chosen["reported_value"])
            )
        )
        yoy_str = f"{chosen['reported_yoy_pct']:+.2f}" if pd.notna(chosen["reported_yoy_pct"]) else "N/A"
        st.metric("Reported Actual", rep_str, f"YoY: {yoy_str}")
        st.markdown(f"**Status:** {chosen['direction_match_status']}")
        st.markdown(f"[Open SEC Filing ({chosen['accession_number']})]({chosen['filing_url']})")
        try:
            drvs = json.loads(str(chosen["driver_keywords_json"]))
        except Exception:
            drvs = []
        if drvs:
            st.caption(f"Matched explanation phrases: {', '.join(drvs)}")

    with right:
        if int(chosen["explanation_found"]) == 1 and pd.notna(chosen["extracted_passage"]):
            st.markdown("**Extracted Supporting MD&A Passage:**")
            st.info(str(chosen["extracted_passage"]))
        else:
            st.warning("Management explanation not found in extracted MD&A passages for this topic; inspect the full MD&A section below.")

    full_mda_row = mda_sections[mda_sections["mda_id"] == chosen["mda_id"]]
    if not full_mda_row.empty:
        with st.expander("Full Original MD&A Section Text"):
            st.text(str(full_mda_row.iloc[0]["raw_text"]))
