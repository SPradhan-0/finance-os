"""Page 19: SOX-Inspired Internal Control Testing, Tie-Outs, Exceptions & Sign-Off."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.app.data_loader import load_table
from src.app.ui_components import is_read_only_demo, render_page_header
from src.controls.framework import (
    run_internal_controls,
    submit_review_decision,
    update_exception_status,
)


def render() -> None:
    render_page_header(
        "Internal Controls & Tie-Outs",
        "SOX-inspired automated validation controls, SEC filing tie-outs, exception tracking, and human sign-off",
        data_badge="Analytical Control Framework",
    )
    read_only = is_read_only_demo()

    st.info(
        "Educational & Analytical Framework Notice: This module implements SOX-inspired reconciliation "
        "and evidence documentation controls for analytical assurance. It is not a claim of formal SOX 404 compliance. "
        "Controls are never automatically approved; reviewer sign-off requires explicit human action."
    )

    if read_only:
        st.info("Online demo mode: viewing is enabled; control runs and reviewer updates are disabled.")
    else:
        col_btn, _ = st.columns([1.2, 3.0])
        if col_btn.button("Run All Automated Controls Now"):
            stats = run_internal_controls()
            st.cache_data.clear()
            st.success(
                f"Recorded {stats['executions']} control executions "
                f"(PASS={stats['passes']}, WARN={stats['warns']}, FAIL={stats['fails']}, "
                f"NOT RUN={stats.get('not_runs', 0)}, Tie-Out Rows={stats['tie_out_rows']})."
            )
            st.rerun()

    defs = load_table("control_definitions")
    execs = load_table("control_executions")
    recons = load_table("reconciliation_results")
    exceptions = load_table("control_exceptions")
    exception_history = load_table("control_exception_history")
    reviews = load_table("review_documentation")

    if execs.empty:
        st.warning("No control executions recorded yet. Click 'Run All Automated Controls Now' above.")
        return

    # Use latest execution per (control_id, ticker) for top-level KPI summary while preserving history
    latest_execs = execs.sort_values("execution_id").groupby(["control_id", "ticker"], as_index=False).tail(1)
    open_exc = exceptions[exceptions["exception_status"].isin(["Open", "Under Investigation"])] if not exceptions.empty else pd.DataFrame()
    approved_cnt = int((reviews["approval_status"] == "Approved").sum()) if not reviews.empty else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Latest Control Runs", f"{len(latest_execs)}")
    k2.metric("PASS", f"{int((latest_execs['status'] == 'PASS').sum())}")
    k3.metric("WARN / FAIL", f"{int((latest_execs['status'] == 'WARN').sum())} / {int((latest_execs['status'] == 'FAIL').sum())}")
    k4.metric("Open Exceptions", f"{len(open_exc)}")
    k5.metric("Explicitly Approved", f"{approved_cnt} / {len(reviews)}")

    tab_tie, tab_exec, tab_exc, tab_rev = st.tabs(
        [
            "Financial Statement Tie-Outs",
            "Control Executions & Evidence",
            "Exception Management",
            "Reviewer Sign-Off Workflow",
        ]
    )

    with tab_tie:
        if recons.empty:
            st.info("No reconciliation tie-out rows recorded.")
        else:
            latest_ids = set(latest_execs["execution_id"].tolist())
            r_sub = recons[recons["execution_id"].isin(latest_ids)].copy()
            t_filter = st.multiselect("Filter Companies", sorted(r_sub["ticker"].unique().tolist()), default=sorted(r_sub["ticker"].unique().tolist()), key="tie_t")
            r_disp = r_sub[r_sub["ticker"].isin(t_filter)].sort_values(["ticker", "line_item"]).copy()
            for col in ("source_value", "target_value", "variance_value"):
                r_disp[f"{col}_m"] = (r_disp[col] / 1e6).round(2)
            st.dataframe(
                r_disp[
                    [
                        "ticker",
                        "calendar_quarter",
                        "period_end_date",
                        "line_item",
                        "source_basis",
                        "source_value_m",
                        "target_value_m",
                        "variance_value_m",
                        "status",
                        "notes",
                        "filing_url",
                    ]
                ].rename(
                    columns={
                        "source_value_m": "Source ($M)",
                        "target_value_m": "TickerBell ($M)",
                        "variance_value_m": "Variance ($M)",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
            st.download_button(
                "Download Tie-Out Workpaper (CSV)",
                data=r_disp.to_csv(index=False).encode("utf-8"),
                file_name="tickerbell_tie_outs.csv",
                mime="text/csv",
            )

    with tab_exec:
        c_f1, c_f2, c_f3 = st.columns(3)
        sel_ctrl = c_f1.multiselect("Control ID", sorted(execs["control_id"].unique().tolist()), default=sorted(execs["control_id"].unique().tolist()))
        sel_tk = c_f2.multiselect("Ticker", sorted(execs["ticker"].unique().tolist()), default=sorted(execs["ticker"].unique().tolist()), key="exec_t")
        sel_st = c_f3.multiselect("Status", ["PASS", "WARN", "FAIL", "NOT_RUN"], default=["PASS", "WARN", "FAIL", "NOT_RUN"])
        show_hist = st.checkbox("Include Historical Runs", value=False)
        base_df = execs if show_hist else latest_execs
        e_disp = base_df[
            base_df["control_id"].isin(sel_ctrl)
            & base_df["ticker"].isin(sel_tk)
            & base_df["status"].isin(sel_st)
        ].sort_values(["execution_id"], ascending=False)
        if not defs.empty:
            e_disp = e_disp.merge(defs[["control_id", "control_name"]], on="control_id", how="left")
        st.dataframe(
            e_disp[
                [
                    "execution_id",
                    "control_id",
                    "control_name",
                    "ticker",
                    "calendar_quarter",
                    "status",
                    "expected_result",
                    "actual_result",
                    "supporting_evidence",
                    "executed_at",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )

    with tab_exc:
        if exceptions.empty:
            st.success("No control exceptions logged.")
        else:
            exception_display = exceptions.copy()
            exception_display["exception_status"] = exception_display["exception_status"].replace(
                {"Under Investigation": "In Review"}
            )
            st.dataframe(
                exception_display[
                    [
                        "exception_id",
                        "control_id",
                        "ticker",
                        "calendar_quarter",
                        "severity",
                        "exception_status",
                        "exception_description",
                        "investigation_notes",
                        "resolution_notes",
                        "updated_at",
                    ]
                ].sort_values("exception_id", ascending=False),
                use_container_width=True,
                hide_index=True,
            )
            exc_opts = [
                f"Exception #{int(r.exception_id)} | {r.control_id} {r.ticker} ({r.exception_status}) — {r.exception_description[:55]}"
                for r in exceptions.sort_values("exception_id", ascending=False).itertuples(index=False)
            ]
            exc_rows = exceptions.sort_values("exception_id", ascending=False).reset_index(drop=True)
            e_idx = st.selectbox("Select Exception to Investigate / Resolve", range(len(exc_opts)), format_func=lambda i: exc_opts[i])
            sel_exc = exc_rows.iloc[e_idx]
            if read_only:
                st.caption("Exception changes are disabled in this online demo.")
            else:
                with st.form("exc_update_form"):
                    new_status = st.selectbox(
                        "Exception Status",
                        ["Open", "In Review", "Resolved", "Accepted"],
                        index=["Open", "In Review", "Resolved", "Accepted"].index(
                            "In Review" if str(sel_exc["exception_status"]) == "Under Investigation" else str(sel_exc["exception_status"])
                        ),
                    )
                    inv_notes = st.text_area("Investigation Notes", value=str(sel_exc["investigation_notes"] or ""))
                    res_notes = st.text_area("Resolution Notes", value=str(sel_exc["resolution_notes"] or ""))
                    changed_by = st.text_input(
                        "Updated by (user-entered; identity is not authenticated)",
                        value="",
                    )
                    if st.form_submit_button("Save Exception Update"):
                        update_exception_status(
                            exception_id=int(sel_exc["exception_id"]),
                            exception_status=new_status,
                            investigation_notes=inv_notes,
                            resolution_notes=res_notes,
                            changed_by=changed_by,
                        )
                        st.cache_data.clear()
                        st.success("Exception record updated.")
                        st.rerun()
            with st.expander("Change history"):
                if exception_history.empty:
                    st.caption("No changes recorded yet.")
                else:
                    history = exception_history[
                        exception_history["exception_id"] == int(sel_exc["exception_id"])
                    ].sort_values("history_id", ascending=False)
                    if history.empty:
                        st.caption("No changes recorded for this exception yet.")
                    else:
                        st.dataframe(
                            history[
                                [
                                    "changed_at",
                                    "changed_by",
                                    "old_status",
                                    "new_status",
                                    "old_investigation_notes",
                                    "new_investigation_notes",
                                    "old_resolution_notes",
                                    "new_resolution_notes",
                                ]
                            ],
                            use_container_width=True,
                            hide_index=True,
                        )

    with tab_rev:
        if reviews.empty:
            st.info("No review workflow items found.")
        else:
            rev_merged = reviews.merge(
                execs[["execution_id", "control_id", "status", "actual_result"]],
                left_on="entity_id",
                right_on="execution_id",
                how="left",
            )
            st.dataframe(
                rev_merged[
                    [
                        "review_id",
                        "entity_id",
                        "control_id",
                        "ticker",
                        "calendar_quarter",
                        "status",
                        "prepared_by",
                        "reviewed_by",
                        "review_date",
                        "approval_status",
                        "review_comments",
                    ]
                ].sort_values("entity_id", ascending=False),
                use_container_width=True,
                hide_index=True,
            )
            rev_rows = rev_merged.sort_values("entity_id", ascending=False).reset_index(drop=True)
            rev_opts = [
                f"Exec #{int(r.entity_id)} | {r.control_id} {r.ticker} ({r.status}) — {r.approval_status}"
                for r in rev_rows.itertuples(index=False)
            ]
            r_idx = st.selectbox("Select Control Execution for Explicit Review", range(len(rev_opts)), format_func=lambda i: rev_opts[i])
            sel_rev = rev_rows.iloc[r_idx]
            if read_only:
                st.caption("Reviewer sign-off is disabled in this online demo.")
            else:
                with st.form("review_signoff_form"):
                    prep = st.text_input("Prepared By", value=str(sel_rev["prepared_by"] or "Automated Control Runner"))
                    rev_by = st.text_input("Reviewed By (required for Approval)", value=str(sel_rev["reviewed_by"] or ""))
                    app_opts = ["Pending Review", "Approved", "Changes Requested", "Rejected"]
                    app_st = st.selectbox("Approval Status", app_opts, index=app_opts.index(str(sel_rev["approval_status"])))
                    comments = st.text_area("Review Comments", value=str(sel_rev["review_comments"] or ""))
                    if st.form_submit_button("Submit Review Decision"):
                        try:
                            submit_review_decision(
                                entity_type=str(sel_rev["entity_type"]),
                                entity_id=int(sel_rev["entity_id"]),
                                ticker=str(sel_rev["ticker"]),
                                calendar_quarter=str(sel_rev["calendar_quarter"]) if pd.notna(sel_rev["calendar_quarter"]) else None,
                                prepared_by=prep,
                                reviewed_by=rev_by,
                                review_comments=comments,
                                approval_status=app_st,
                            )
                            st.cache_data.clear()
                            st.success("Review decision saved.")
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))
