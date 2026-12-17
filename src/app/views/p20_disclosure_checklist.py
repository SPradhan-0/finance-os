"""Page 20: Interactive GAAP and SEC Disclosure Completeness Checklist."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import is_read_only_demo, render_page_header
from src.controls.checklist import (
    populate_checklist_evidence,
    update_checklist_evidence_status,
    upsert_checklist_item,
)


def render() -> None:
    render_page_header(
        "GAAP & SEC Disclosure Checklist",
        "Configurable accounting & SEC reporting checklist linked to extracted filing evidence",
        data_badge="Review Workflow",
    )
    read_only = is_read_only_demo()
    if read_only:
        st.info("Online demo mode: checklist findings are available to review; edits are disabled.")

    st.caption(
        "Items explicitly distinguish authoritative GAAP/SEC regulatory requirements from analytical review suggestions. "
        "Items marked as requiring professional accounting judgment stay in 'Requires Review' until verified by a reviewer."
    )
    st.caption("Evidence Finding is the automated screen result. Review Progress is a separate, human-maintained work status.")

    items = load_table("disclosure_checklist_items")
    evidence = load_table("disclosure_evidence")
    if items.empty or evidence.empty:
        st.warning("Checklist items or evidence records are unavailable.")
        return

    merged = evidence.merge(items, on="item_id", how="inner")

    c1, c2, c3, c4, c5 = st.columns(5)
    tickers = sorted(merged["ticker"].unique().tolist())
    sel_ticker = c1.selectbox("Company", tickers, index=tickers.index("PG") if "PG" in tickers else 0)
    sel_form = c2.selectbox("Filing Form", sorted(merged["form"].unique().tolist()))
    sel_type = c3.selectbox("Item Type", ["All", "Regulatory Requirement", "Analytical Review Suggestion"])
    sel_status = c4.multiselect(
        "Status",
        ["Present", "Missing", "Not Applicable", "Requires Review"],
        default=["Present", "Missing", "Not Applicable", "Requires Review"],
    )
    progress_options = ["Not Started", "In Progress", "Complete", "Not Applicable"]
    sel_progress = c5.multiselect("Review Progress", progress_options, default=progress_options)

    sub = merged[(merged["ticker"] == sel_ticker) & (merged["form"] == sel_form)].copy()
    if sel_type != "All":
        sub = sub[sub["item_type"] == sel_type]
    if sel_status:
        sub = sub[sub["status"].isin(sel_status)]
    if sel_progress:
        sub = sub[sub["review_progress"].isin(sel_progress)]
    sub = sub.sort_values("sort_order").reset_index(drop=True)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Checklist Items Shown", f"{len(sub)}")
    m2.metric("Present", f"{int((sub['status'] == 'Present').sum())}")
    m3.metric("Requires Review", f"{int((sub['status'] == 'Requires Review').sum())}")
    m4.metric("Human review complete", f"{int((sub['review_progress'] == 'Complete').sum())} / {len(sub)}")

    if sub.empty:
        st.info("No checklist items match the current filter.")
        return

    disp_cols = [
        "item_id",
        "category",
        "requirement_title",
        "item_type",
        "regulatory_reference",
        "applicable_forms",
        "requires_judgment",
        "status",
        "review_progress",
        "reviewed_by",
        "review_date",
    ]
    st.dataframe(sub[disp_cols].rename(columns={"status": "Evidence Finding", "review_progress": "Review Progress"}), use_container_width=True, hide_index=True)

    st.download_button(
        "Download Checklist Workpaper (CSV)",
        data=sub.to_csv(index=False).encode("utf-8"),
        file_name=f"tickerbell_checklist_{sel_ticker}_{sel_form}.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("Inspect Filing Evidence & Update Review")
    ev_opts = [
        f"{r.item_id} ({r.category}) [{r.status}] — {r.requirement_title[:65]}"
        for r in sub.itertuples(index=False)
    ]
    idx = st.selectbox("Select Checklist Item", range(len(ev_opts)), format_func=lambda i: ev_opts[i])
    row = sub.iloc[idx]

    left, right = st.columns([1.1, 1.2])
    with left:
        st.markdown(f"**Requirement:** {row['requirement_description']}")
        st.markdown(f"**Reference:** `{row['regulatory_reference']}` | **Type:** `{row['item_type']}` | **Judgment Required:** `{'Yes' if int(row['requires_judgment']) == 1 else 'No'}`")
        st.markdown(f"[Open SEC Filing ({row['accession_number']})]({row['filing_url']})")
        st.text_area("Linked Filing Evidence", value=str(row["evidence_text"] or ""), height=180, disabled=True)

    with right:
        if read_only:
            st.caption("Checklist edits are disabled in this online demo.")
        else:
            with st.form("checklist_review_form"):
                st_opts = ["Present", "Missing", "Not Applicable", "Requires Review"]
                new_st = st.selectbox("Evidence Finding", st_opts, index=st_opts.index(str(row["status"])))
                new_progress = st.selectbox(
                    "Review Progress",
                    progress_options,
                    index=progress_options.index(str(row["review_progress"])),
                )
                rev_by = st.text_input("Reviewed By", value=str(row["reviewed_by"] or ""))
                comments = st.text_area("Reviewer Comments", value=str(row["reviewer_comments"] or ""), height=120)
                if st.form_submit_button("Save Checklist Review"):
                    update_checklist_evidence_status(
                        evidence_id=int(row["evidence_id"]),
                        status=new_st,
                        reviewer_comments=comments,
                        reviewed_by=rev_by,
                        review_progress=new_progress,
                    )
                    st.cache_data.clear()
                    st.success("Checklist item updated.")
                    st.rerun()

    if not read_only:
        with st.expander("Configure Checklist Items (Add or Update Requirement)"):
            with st.form("config_checklist_form"):
                c_a, c_b = st.columns(2)
                new_id = c_a.text_input("Item ID", placeholder="e.g., SUPP-01")
                new_cat = c_b.selectbox(
                    "Category",
                    sorted(items["category"].unique().tolist()),
                )
                new_title = st.text_input("Requirement Title")
                new_desc = st.text_area("Requirement Description")
                c_c, c_d, c_e = st.columns(3)
                new_type = c_c.selectbox("Item Type", ["Regulatory Requirement", "Analytical Review Suggestion"])
                new_forms = c_d.text_input("Applicable Forms", value="10-K, 10-Q")
                new_ref = c_e.text_input("Authoritative / Source Reference", placeholder="e.g., ASC 405-50")
                req_j = st.checkbox("Requires Professional Accounting Judgment", value=True)
                if st.form_submit_button("Add / Update Checklist Item & Re-Screen"):
                    if new_id.strip() and new_title.strip():
                        upsert_checklist_item(
                            item_id=new_id,
                            category=new_cat,
                            requirement_title=new_title,
                            requirement_description=new_desc or new_title,
                            item_type=new_type,
                            applicable_forms=new_forms,
                            regulatory_reference=new_ref or "User Configured",
                            requires_judgment=req_j,
                        )
                        populate_checklist_evidence()
                        st.cache_data.clear()
                        st.success(f"Saved checklist item {new_id}.")
                        st.rerun()
                    else:
                        st.error("Item ID and Requirement Title are required.")
