"""Module Three: SOX-inspired internal control testing, tie-outs, exceptions, and review workflow.

Note: This is an educational and analytical internal control framework inspired by SOX
documentation concepts; it does not represent formal SOX 404 compliance or audit attestation.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterable
import numpy as np
import pandas as pd

from src.analytics.screens import sec_filing_index_url, tie_out_latest_reported_quarter
from src.analytics.statements import validate_gaap_identities
from src.config import DB_PATH
from src.storage.db import db_session, init_schema, read_table


CONTROL_DEFINITIONS_SEED: tuple[dict[str, Any], ...] = (
    {
        "control_id": "CTRL-01",
        "control_name": "Financial Data Completeness",
        "category": "Completeness",
        "description": "Verify that core financial statement fields (revenue, net income, total assets, equity, operating cash flow) are populated across all reporting quarters.",
        "control_objective": "Ensure no silent data gaps in standardized quarterly financial statements.",
        "frequency": "Quarterly",
        "threshold_description": "0 missing core items across revenue, net_income, total_assets, operating_cash_flow; >= 95% overall 10-field completeness.",
    },
    {
        "control_id": "CTRL-02",
        "control_name": "Duplicate Record Prevention",
        "category": "Uniqueness",
        "description": "Verify absence of duplicate natural keys across standardized_financials, sec_filings, filing_documents, and extracted_disclosures.",
        "control_objective": "Prevent double-counting from repeated ingestion or standardization runs.",
        "frequency": "Per Pipeline Run",
        "threshold_description": "0 duplicate natural key records.",
    },
    {
        "control_id": "CTRL-03",
        "control_name": "Reporting Period Continuity",
        "category": "Completeness",
        "description": "Verify continuous sequential calendar-quarter coverage without missing intermediate quarters.",
        "control_objective": "Detect missing 10-Q/10-K filings or dropped periods during alignment.",
        "frequency": "Quarterly",
        "threshold_description": "0 missing intermediate calendar quarters between first and latest quarter.",
    },
    {
        "control_id": "CTRL-04",
        "control_name": "Unexpected Period-over-Period Change Screening",
        "category": "Analytical Review",
        "description": "Screen quarterly revenue and operating margin changes for extreme statistical moves (|YoY| >= 35% or |Z-score| >= 3.0) requiring analyst investigation.",
        "control_objective": "Flag unusual movements for management/MD&A corroboration (non-fraud analytical check).",
        "frequency": "Quarterly",
        "threshold_description": "Flag quarters where |revenue_yoy_pct| >= 35% or |max_abs_zscore| >= 3.0 as WARN for review.",
    },
    {
        "control_id": "CTRL-05",
        "control_name": "SEC XBRL Filing Tie-Out Consistency",
        "category": "Accuracy & Provenance",
        "description": "Tie standardized reported-quarter revenue, operating income, and operating cash flow back to raw SEC EDGAR XBRL facts and filing URLs.",
        "control_objective": "Confirm zero drift between SEC Company Facts XBRL submissions and standardized SQLite values.",
        "frequency": "Quarterly",
        "threshold_description": "Absolute difference < $1.00 on matched reported_q filing.",
    },
    {
        "control_id": "CTRL-06",
        "control_name": "Financial Statement & DuPont Arithmetic Identities",
        "category": "Arithmetic Integrity",
        "description": "Verify Gross Profit = Revenue - COGS, Assets = Liabilities + Equity, and 3-step DuPont ROE = Reported TTM ROE.",
        "control_objective": "Confirm accounting identities hold across all firm-quarters.",
        "frequency": "Quarterly",
        "threshold_description": "GP/BS identity error < 2.0% and DuPont ROE error < 0.001%.",
    },
    {
        "control_id": "CTRL-07",
        "control_name": "Cash Flow Reconciliation Control",
        "category": "Cash Flow Integrity",
        "description": "Verify Free Cash Flow = Operating Cash Flow - CapEx and check Cash Flow statement bridge (OCF + ICF + FCF vs. net change in cash).",
        "control_objective": "Validate internal consistency of cash flow statement figures and derived FCF.",
        "frequency": "Quarterly",
        "threshold_description": "FCF arithmetic variance < $1.00; cash bridge variance flagged as WARN when FX/restricted cash differs.",
    },
    {
        "control_id": "CTRL-08",
        "control_name": "Source-to-Output Consistency",
        "category": "End-to-End Integrity",
        "description": "Compare source standardized_financials values against downstream panel_dataset and financial_ratios outputs.",
        "control_objective": "Confirm zero calculation or merge distortion between storage and analytics layers.",
        "frequency": "Per Pipeline Run",
        "threshold_description": "Max variance < $1.00 across revenue, operating_income, net_income, operating_cash_flow.",
    },
)


def seed_control_definitions(db_path: Path = DB_PATH) -> None:
    """Seed or update active internal control definitions idempotently."""
    init_schema(db_path)
    with db_session(db_path) as conn:
        for item in CONTROL_DEFINITIONS_SEED:
            conn.execute(
                """
                INSERT INTO control_definitions (
                    control_id, control_name, category, description,
                    control_objective, frequency, threshold_description, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(control_id) DO UPDATE SET
                    control_name = excluded.control_name,
                    category = excluded.category,
                    description = excluded.description,
                    control_objective = excluded.control_objective,
                    frequency = excluded.frequency,
                    threshold_description = excluded.threshold_description;
                """,
                (
                    item["control_id"],
                    item["control_name"],
                    item["category"],
                    item["description"],
                    item["control_objective"],
                    item["frequency"],
                    item["threshold_description"],
                ),
            )


def _quarter_to_int(cq: str) -> int:
    yr, q = cq.split("Q")
    return int(yr) * 4 + (int(q) - 1)


def _int_to_quarter(val: int) -> str:
    yr, q0 = divmod(val, 4)
    return f"{yr}Q{q0 + 1}"


def _reconcile_ytd_diff_item(
    raw_facts: pd.DataFrame,
    ticker: str,
    item: str,
    end_date: str,
    filed_date: str,
    source_form: str,
) -> tuple[float | None, str | None]:
    """Reconcile a YTD-differenced quarterly item (YTD_t - YTD_{t-1}) from raw XBRL facts."""
    pool = raw_facts[
        (raw_facts["ticker"] == ticker)
        & (raw_facts["canonical_item"] == item)
        & (raw_facts["form"].isin(["10-Q", "10-K"]))
        & (raw_facts["duration_days"] >= 140)
    ].copy()
    if pool.empty:
        return None, None
    cur_pool = pool[pool["end_date"].astype(str).str.slice(0, 10) == end_date]
    same_f = cur_pool[
        (cur_pool["filed"].astype(str).str.slice(0, 10) == filed_date)
        & (cur_pool["form"] == source_form)
    ]
    cur_pick = (same_f if not same_f.empty else cur_pool).sort_values("filed", ascending=False)
    if cur_pick.empty:
        return None, None
    cur_row = cur_pick.iloc[0]
    cur_start = pd.to_datetime(cur_row["start_date"])
    cur_end = pd.to_datetime(cur_row["end_date"])

    prior_pool = pool[pool["tag"] == cur_row["tag"]].copy()
    prior_pool["start_dt"] = pd.to_datetime(prior_pool["start_date"])
    prior_pool["end_dt"] = pd.to_datetime(prior_pool["end_date"])
    prior_pool = prior_pool[
        ((prior_pool["start_dt"] - cur_start).abs().dt.days <= 7)
        & ((cur_end - prior_pool["end_dt"]).dt.days.between(65, 115))
    ].sort_values("filed", ascending=False)
    if prior_pool.empty:
        return None, None
    prev_row = prior_pool.iloc[0]
    reconciled_val = float(cur_row["val"]) - float(prev_row["val"])
    note = (
        f"YTD bridge: {float(cur_row['val'])/1e6:,.1f}M ({str(cur_row['end_date'])[:10]}) "
        f"- {float(prev_row['val'])/1e6:,.1f}M ({str(prev_row['end_date'])[:10]})"
    )
    return reconciled_val, note


def _latest_filing_lookup(filings_df: pd.DataFrame, companies_df: pd.DataFrame) -> dict[str, tuple[str, str]]:
    """Map ticker -> (accession_number, filing_url) for latest filing."""
    cik_map = (
        dict(zip(companies_df["ticker"], companies_df["cik"]))
        if not companies_df.empty
        else {}
    )
    out: dict[str, tuple[str, str]] = {}
    if filings_df.empty:
        return out
    for ticker, grp in filings_df.sort_values("filing_date", ascending=False).groupby("ticker"):
        accn = str(grp.iloc[0]["accession_number"])
        cik = cik_map.get(str(ticker), "")
        url = sec_filing_index_url(cik, accn) if cik else ""
        out[str(ticker)] = (accn, url)
    return out


def _record_execution(
    conn: sqlite3.Connection,
    *,
    control_id: str,
    ticker: str,
    calendar_quarter: str | None,
    period_end_date: str | None,
    accession_number: str | None,
    filing_url: str | None,
    executed_at: str,
    expected_result: str,
    actual_result: str,
    variance_value: float | None,
    variance_pct: float | None,
    status: str,
    supporting_evidence: str,
    exception_description: str | None = None,
    severity: str = "Medium",
) -> int:
    cur = conn.execute(
        """
        INSERT INTO control_executions (
            control_id, ticker, calendar_quarter, period_end_date,
            accession_number, filing_url, executed_at, expected_result,
            actual_result, variance_value, variance_pct, status,
            supporting_evidence, exception_description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            control_id,
            ticker,
            calendar_quarter,
            period_end_date,
            accession_number,
            filing_url,
            executed_at,
            expected_result,
            actual_result,
            variance_value,
            variance_pct,
            status,
            supporting_evidence,
            exception_description,
        ),
    )
    exec_id = int(cur.lastrowid)

    # Create review_documentation placeholder with Pending Review (never auto-approved)
    conn.execute(
        """
        INSERT INTO review_documentation (
            entity_type, entity_id, ticker, calendar_quarter,
            prepared_by, reviewed_by, review_date, review_comments,
            approval_status, updated_at
        ) VALUES ('control_execution', ?, ?, ?, 'Automated Control Runner', '', '', '', 'Pending Review', ?)
        ON CONFLICT(entity_type, entity_id) DO NOTHING;
        """,
        (exec_id, ticker, calendar_quarter, executed_at),
    )

    if status in ("FAIL", "WARN"):
        desc = exception_description or f"{control_id} returned {status}: {actual_result}"
        conn.execute(
            """
            INSERT INTO control_exceptions (
                execution_id, control_id, ticker, calendar_quarter,
                severity, exception_status, exception_description,
                investigation_notes, resolution_notes, opened_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'Open', ?, '', '', ?, ?)
            ON CONFLICT(execution_id) DO NOTHING;
            """,
            (exec_id, control_id, ticker, calendar_quarter, severity, desc, executed_at, executed_at),
        )
    return exec_id


def run_internal_controls(
    db_path: Path = DB_PATH,
    tickers: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Execute all 8 automated SOX-inspired controls and tie-outs, preserving historical runs."""
    seed_control_definitions(db_path)

    std_q = read_table("standardized_financials", db_path=db_path)
    ratios = read_table("financial_ratios", db_path=db_path)
    panel = read_table("panel_dataset", db_path=db_path)
    raw_facts = read_table("raw_xbrl_facts", db_path=db_path)
    filings = read_table("sec_filings", db_path=db_path)
    companies = read_table("companies", db_path=db_path)
    anomalies = read_table("statistical_anomalies", db_path=db_path)
    disclosures = read_table("extracted_disclosures", db_path=db_path)

    if std_q.empty or companies.empty:
        return {"executions": 0, "passes": 0, "warns": 0, "fails": 0, "not_runs": 0, "tie_out_rows": 0}

    all_tickers = sorted(companies["ticker"].tolist())
    target_tickers = sorted(set(tickers) & set(all_tickers)) if tickers else all_tickers
    latest_filings = _latest_filing_lookup(filings, companies)
    executed_at = datetime.now(timezone.utc).isoformat()

    gaap_checks = validate_gaap_identities(panel) if not panel.empty else pd.DataFrame()

    exec_count = 0
    passes = 0
    warns = 0
    fails = 0
    not_runs = 0
    tie_out_rows = 0

    def _tally(st_val: str) -> None:
        nonlocal exec_count, passes, warns, fails, not_runs
        exec_count += 1
        if st_val == "PASS":
            passes += 1
        elif st_val == "WARN":
            warns += 1
        elif st_val == "FAIL":
            fails += 1
        elif st_val == "NOT_RUN":
            not_runs += 1

    with db_session(db_path) as conn:
        for ticker in target_tickers:
            sub_q = std_q[std_q["ticker"] == ticker].sort_values("calendar_quarter").reset_index(drop=True)
            sub_r = ratios[ratios["ticker"] == ticker].sort_values("calendar_quarter").reset_index(drop=True) if not ratios.empty else pd.DataFrame()
            latest_q = str(sub_q["calendar_quarter"].iloc[-1]) if not sub_q.empty else None
            latest_end = str(sub_q["period_end_date"].iloc[-1]) if not sub_q.empty else None
            accn, f_url = latest_filings.get(ticker, (None, None))

            # CTRL-01: Completeness
            req_cols = ["revenue", "net_income", "total_assets", "stockholders_equity", "operating_cash_flow"]
            missing_req = int(
                sum(sub_q[c].isna().sum() if c in sub_q.columns else len(sub_q) for c in req_cols)
            )
            total_cells = len(sub_q) * len(req_cols)
            comp_pct = ((total_cells - missing_req) / total_cells * 100.0) if total_cells else 0.0
            st1 = "PASS" if missing_req == 0 else "FAIL"
            _record_execution(
                conn,
                control_id="CTRL-01",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="0 missing core cells (100% completeness)",
                actual_result=f"{missing_req} missing cells across {len(sub_q)} quarters ({comp_pct:.2f}%)",
                variance_value=float(missing_req),
                variance_pct=round(100.0 - comp_pct, 4),
                status=st1,
                supporting_evidence=f"Checked {req_cols} across {len(sub_q)} standardized quarters.",
                exception_description=None if st1 == "PASS" else f"{missing_req} missing required statement cells.",
                severity="High",
            )
            _tally(st1)

            # CTRL-02: Duplicate Record Prevention
            dup_std = int(sub_q.duplicated(subset=["ticker", "calendar_quarter"]).sum())
            sub_f = filings[filings["ticker"] == ticker] if not filings.empty else pd.DataFrame()
            dup_fil = int(sub_f.duplicated(subset=["ticker", "accession_number"]).sum()) if not sub_f.empty else 0
            sub_d = disclosures[disclosures["ticker"] == ticker] if not disclosures.empty else pd.DataFrame()
            dup_disc = (
                int(sub_d.duplicated(subset=["ticker", "accession_number", "note_title", "category_key"]).sum())
                if not sub_d.empty
                else 0
            )
            total_dups = dup_std + dup_fil + dup_disc
            st2 = "PASS" if total_dups == 0 else "FAIL"
            _record_execution(
                conn,
                control_id="CTRL-02",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="0 duplicate natural keys",
                actual_result=f"{total_dups} duplicates (std={dup_std}, filings={dup_fil}, disclosures={dup_disc})",
                variance_value=float(total_dups),
                variance_pct=0.0 if total_dups == 0 else 100.0,
                status=st2,
                supporting_evidence="Checked unique keys on standardized_financials, sec_filings, extracted_disclosures.",
                exception_description=None if st2 == "PASS" else f"Detected {total_dups} duplicate key rows.",
                severity="High",
            )
            _tally(st2)

            # CTRL-03: Reporting Period Continuity
            q_ints = sorted({_quarter_to_int(str(q)) for q in sub_q["calendar_quarter"]})
            missing_qs: list[str] = []
            if len(q_ints) >= 2:
                expected_set = set(range(q_ints[0], q_ints[-1] + 1))
                missing_qs = [_int_to_quarter(x) for x in sorted(expected_set - set(q_ints))]
            st3 = "PASS" if not missing_qs else "FAIL"
            _record_execution(
                conn,
                control_id="CTRL-03",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="0 missing calendar quarters",
                actual_result=f"{len(missing_qs)} missing quarters ({sub_q['calendar_quarter'].min()} to {sub_q['calendar_quarter'].max()})",
                variance_value=float(len(missing_qs)),
                variance_pct=round(len(missing_qs) / max(len(q_ints), 1) * 100.0, 2),
                status=st3,
                supporting_evidence=f"Continuous quarterly span {sub_q['calendar_quarter'].min()}..{sub_q['calendar_quarter'].max()} ({len(q_ints)} quarters). Missing: {missing_qs or 'None'}",
                exception_description=None if st3 == "PASS" else f"Missing calendar quarters: {', '.join(missing_qs)}",
                severity="High",
            )
            _tally(st3)

            # CTRL-04: Unexpected Changes / Statistical Variance Screening (non-fraud analytical flag)
            extreme_rows = pd.DataFrame()
            if not sub_r.empty:
                extreme_rows = sub_r[sub_r["revenue_yoy_pct"].abs() >= 35.0]
            sub_anom = (
                anomalies[(anomalies["ticker"] == ticker) & (anomalies["max_abs_zscore"] >= 3.0)]
                if not anomalies.empty
                else pd.DataFrame()
            )
            flagged_qs = sorted(
                set(extreme_rows["calendar_quarter"].tolist() if not extreme_rows.empty else [])
                | set(sub_anom["calendar_quarter"].tolist() if not sub_anom.empty else [])
            )
            st4 = "PASS" if not flagged_qs else "WARN"
            max_z = float(sub_anom["max_abs_zscore"].max()) if not sub_anom.empty else 0.0
            _record_execution(
                conn,
                control_id="CTRL-04",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="0 extreme shifts (|Rev YoY| >= 35% or |z| >= 3.0)",
                actual_result=f"{len(flagged_qs)} quarters flagged for analytical review",
                variance_value=float(len(flagged_qs)),
                variance_pct=round(max_z, 3),
                status=st4,
                supporting_evidence=(
                    f"Analytical review flags (non-fraud): {', '.join(flagged_qs[-6:])}"
                    if flagged_qs
                    else "All quarters within normal statistical operating bands."
                ),
                exception_description=(
                    None
                    if st4 == "PASS"
                    else f"Analytical review recommended for large variance quarters: {', '.join(flagged_qs[-6:])}"
                ),
                severity="Low",
            )
            _tally(st4)

            # CTRL-05: SEC XBRL Filing Tie-Out Consistency (reuse tie_out_latest_reported_quarter + YTD bridge)
            tied = tie_out_latest_reported_quarter(std_q, raw_facts, ticker) if not raw_facts.empty else pd.DataFrame()
            if tied.empty:
                st5 = "WARN"
                max_diff = None
                t_accn, t_url, t_q, t_end = accn, f_url, latest_q, latest_end
                ev5 = "No matching reported_q XBRL tie-out facts available."
                exc5 = "Missing raw_xbrl_facts match for latest reported quarter."
            else:
                # Check if standardized row used derived_ytd_diff for YTD-only items (e.g., OCF in Q2/Q3)
                std_match = sub_q[sub_q["calendar_quarter"] == str(tied.iloc[0]["calendar_quarter"])]
                tag_prov = {}
                if not std_match.empty and pd.notna(std_match.iloc[0].get("tag_provenance_json")):
                    try:
                        tag_prov = json.loads(str(std_match.iloc[0]["tag_provenance_json"]))
                    except Exception:
                        tag_prov = {}

                adjusted_rows: list[dict[str, Any]] = []
                for tr in tied.to_dict("records"):
                    prov_str = tag_prov.get(tr["line_item"], "")
                    if "derived_ytd_diff" in prov_str and abs(float(tr["diff_usd"])) >= 1.0:
                        ytd_val, ytd_note = _reconcile_ytd_diff_item(
                            raw_facts,
                            ticker=ticker,
                            item=str(tr["line_item"]),
                            end_date=str(tr["period_end_date"]),
                            filed_date=str(tr["filed"]),
                            source_form=str(tr["form"]),
                        )
                        if ytd_val is not None:
                            tr["xbrl_usd"] = ytd_val
                            tr["diff_usd"] = float(tr["standardized_usd"]) - ytd_val
                            tr["filing_match"] = f"{tr['filing_match']} | {ytd_note}"
                    adjusted_rows.append(tr)
                tied = pd.DataFrame(adjusted_rows)

                max_diff = float(tied["diff_usd"].abs().max())
                same_f = bool(tied["filing_match"].str.startswith("Same filing date and form").all())
                t_head = tied.iloc[0]
                t_accn = str(t_head["accession"])
                t_url = str(t_head["filing_url"])
                t_q = str(t_head["calendar_quarter"])
                t_end = str(t_head["period_end_date"])
                st5 = "PASS" if (max_diff < 1.0 and same_f) else ("WARN" if max_diff < 1.0 else "FAIL")
                ev5 = f"Tied {len(tied)} items for {t_q} ({t_head['form']}, {t_accn}): max diff = ${max_diff:,.2f}."
                exc5 = None if st5 == "PASS" else f"Tie-out variance ${max_diff:,.2f} or cross-filing fallback on {t_q}."
            exec_id_5 = _record_execution(
                conn,
                control_id="CTRL-05",
                ticker=ticker,
                calendar_quarter=t_q,
                period_end_date=t_end,
                accession_number=t_accn,
                filing_url=t_url,
                executed_at=executed_at,
                expected_result="Variance < $1.00 on same SEC filing",
                actual_result=f"Max diff ${max_diff:,.2f}" if max_diff is not None else "No tie-out rows",
                variance_value=max_diff,
                variance_pct=0.0 if (max_diff is not None and max_diff < 1.0) else None,
                status=st5,
                supporting_evidence=ev5,
                exception_description=exc5,
                severity="High",
            )
            _tally(st5)

            if not tied.empty:
                for tr in tied.itertuples(index=False):
                    pct_v = (
                        (float(tr.diff_usd) / abs(float(tr.xbrl_usd)) * 100.0)
                        if float(tr.xbrl_usd) != 0
                        else 0.0
                    )
                    row_st = "PASS" if abs(float(tr.diff_usd)) < 1.0 else "FAIL"
                    conn.execute(
                        """
                        INSERT INTO reconciliation_results (
                            execution_id, ticker, calendar_quarter, period_end_date,
                            accession_number, filing_url, line_item, source_basis,
                            source_value, target_value, variance_value, variance_pct,
                            status, notes, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(execution_id, ticker, calendar_quarter, line_item) DO NOTHING;
                        """,
                        (
                            exec_id_5,
                            ticker,
                            str(tr.calendar_quarter),
                            str(tr.period_end_date),
                            str(tr.accession),
                            str(tr.filing_url),
                            str(tr.line_item),
                            f"SEC XBRL ({tr.xbrl_tag} / {tr.form})",
                            float(tr.xbrl_usd),
                            float(tr.standardized_usd),
                            float(tr.diff_usd),
                            round(pct_v, 6),
                            row_st,
                            str(tr.filing_match),
                            executed_at,
                        ),
                    )
                    tie_out_rows += 1

            # CTRL-06: GAAP Arithmetic & DuPont Identities (reuse validate_gaap_identities + ratios)
            sub_gc = gaap_checks[gaap_checks["ticker"] == ticker] if not gaap_checks.empty else pd.DataFrame()
            gp_fail = int((sub_gc["gp_evaluable"] & ~sub_gc["gp_valid"]).sum()) if not sub_gc.empty else 0
            bs_fail = int((sub_gc["bs_evaluable"] & ~sub_gc["bs_valid"]).sum()) if not sub_gc.empty else 0
            gp_missing = int((~sub_gc["gp_evaluable"]).sum()) if not sub_gc.empty else len(sub_q)
            bs_missing = int((~sub_gc["bs_evaluable"]).sum()) if not sub_gc.empty else len(sub_q)
            dp_evaluable = sub_r["dupont_reconciled"].notna() if not sub_r.empty else pd.Series(dtype=bool)
            dp_pass = sub_r["dupont_reconciled"].eq(1) if not sub_r.empty else pd.Series(dtype=bool)
            dp_fail = int((dp_evaluable & ~dp_pass).sum()) if not sub_r.empty else 0
            dp_missing = int((~dp_evaluable).sum()) if not sub_r.empty else len(sub_q)
            max_dp_err = float(sub_r["dupont_identity_err_pct"].max()) if (not sub_r.empty and sub_r["dupont_identity_err_pct"].notna().any()) else 0.0
            total_id_fail = gp_fail + bs_fail + dp_fail
            missing_identity_checks = gp_missing + bs_missing + dp_missing
            st6 = "FAIL" if total_id_fail else ("NOT_RUN" if missing_identity_checks else "PASS")
            _record_execution(
                conn,
                control_id="CTRL-06",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="0 identity failures (GP, BS, DuPont)",
                actual_result=f"{total_id_fail} failures; {missing_identity_checks} checks lacked required inputs across {len(sub_q)} quarters (max DuPont err {max_dp_err:.6f}%)",
                variance_value=float(total_id_fail),
                variance_pct=round(max_dp_err, 6),
                status=st6,
                supporting_evidence=f"GP failures/missing={gp_fail}/{gp_missing}; BS={bs_fail}/{bs_missing}; DuPont={dp_fail}/{dp_missing} out of {len(sub_q)} quarters.",
                exception_description=None if st6 == "PASS" else f"Accounting identity checks failed or could not run: GP={gp_fail} failed/{gp_missing} missing, BS={bs_fail}/{bs_missing}, DuPont={dp_fail}/{dp_missing}.",
                severity="High",
            )
            _tally(st6)

            # CTRL-07: Cash Flow Reconciliation (FCF = OCF - CapEx + CF bridge check)
            fcf_diffs = []
            fcf_missing = len(sub_r)
            if not sub_r.empty:
                valid_cf = sub_r.dropna(subset=["operating_cash_flow", "capex", "free_cash_flow"])
                fcf_missing = len(sub_r) - len(valid_cf)
                if not valid_cf.empty:
                    fcf_diffs = (valid_cf["free_cash_flow"] - (valid_cf["operating_cash_flow"] - valid_cf["capex"])).abs()
            max_fcf_diff = float(fcf_diffs.max()) if len(fcf_diffs) > 0 else None
            # Also check OCF + ICF + FCF vs change in cash_and_equivalents on latest quarter
            cf_bridge_note = "Cash bridge not evaluated"
            bridge_diff: float | None = None
            if len(sub_q) >= 2:
                cur = sub_q.iloc[-1]
                prev = sub_q.iloc[-2]
                if all(pd.notna(cur.get(c)) for c in ("operating_cash_flow", "investing_cash_flow", "financing_cash_flow", "cash_and_equivalents")) and pd.notna(prev.get("cash_and_equivalents")):
                    sum_cf = float(cur["operating_cash_flow"]) + float(cur["investing_cash_flow"]) + float(cur["financing_cash_flow"])
                    delta_cash = float(cur["cash_and_equivalents"]) - float(prev["cash_and_equivalents"])
                    bridge_diff = delta_cash - sum_cf
                    cf_bridge_note = f"Latest Q cash delta ${delta_cash/1e6:,.1f}M vs (OCF+ICF+FCF) ${sum_cf/1e6:,.1f}M (FX/restricted cash diff ${bridge_diff/1e6:,.1f}M)"
            st7 = (
                "FAIL" if max_fcf_diff is not None and max_fcf_diff >= 1.0
                else "WARN" if bridge_diff is not None and abs(bridge_diff) >= 1.0
                else "NOT_RUN" if max_fcf_diff is None or fcf_missing > 0
                else "PASS"
            )
            exec_id_7 = _record_execution(
                conn,
                control_id="CTRL-07",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="FCF = OCF - CapEx (diff < $1.00)",
                actual_result=f"Max FCF variance ${max_fcf_diff:,.4f}" if max_fcf_diff is not None else "No evaluable FCF rows",
                variance_value=round(max_fcf_diff, 4) if max_fcf_diff is not None else None,
                variance_pct=0.0 if max_fcf_diff is not None and max_fcf_diff < 1.0 else None,
                status=st7,
                supporting_evidence=f"Verified FCF = OCF - CapEx across {len(fcf_diffs)} quarters. {cf_bridge_note}.",
                exception_description=None if st7 == "PASS" else (f"FCF reconciliation error ${max_fcf_diff:,.2f}." if st7 == "FAIL" and max_fcf_diff is not None else f"Cash-flow bridge variance or insufficient source values. {cf_bridge_note}"),
                severity="High",
            )
            _tally(st7)

            if not sub_r.empty and latest_q:
                r_last = sub_r.iloc[-1]
                if pd.notna(r_last.get("operating_cash_flow")) and pd.notna(r_last.get("capex")) and pd.notna(r_last.get("free_cash_flow")):
                    exp_fcf = float(r_last["operating_cash_flow"]) - float(r_last["capex"])
                    act_fcf = float(r_last["free_cash_flow"])
                    conn.execute(
                        """
                        INSERT INTO reconciliation_results (
                            execution_id, ticker, calendar_quarter, period_end_date,
                            accession_number, filing_url, line_item, source_basis,
                            source_value, target_value, variance_value, variance_pct,
                            status, notes, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, 'free_cash_flow', 'OCF - CapEx (Calculated)', ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(execution_id, ticker, calendar_quarter, line_item) DO NOTHING;
                        """,
                        (
                            exec_id_7,
                            ticker,
                            latest_q,
                            latest_end or "",
                            accn,
                            f_url,
                            exp_fcf,
                            act_fcf,
                            act_fcf - exp_fcf,
                            0.0 if abs(act_fcf - exp_fcf) < 1.0 else None,
                            "PASS" if abs(act_fcf - exp_fcf) < 1.0 else "FAIL",
                            cf_bridge_note,
                            executed_at,
                        ),
                    )
                    tie_out_rows += 1

            # CTRL-08: Source-to-Output Consistency (standardized_financials vs financial_ratios)
            max_src_diff = 0.0
            compared_source_cells = 0
            missing_source_cells = 0
            checked_cols = ["revenue", "operating_income", "net_income", "operating_cash_flow"]
            if not sub_r.empty:
                merged_so = sub_q[["calendar_quarter"] + checked_cols].merge(
                    sub_r[["calendar_quarter"] + checked_cols],
                    on="calendar_quarter",
                    suffixes=("_src", "_out"),
                )
                for col in checked_cols:
                    valid_m = merged_so.dropna(subset=[f"{col}_src", f"{col}_out"])
                    compared_source_cells += len(valid_m)
                    missing_source_cells += len(merged_so) - len(valid_m)
                    if not valid_m.empty:
                        d = float((valid_m[f"{col}_src"] - valid_m[f"{col}_out"]).abs().max())
                        max_src_diff = max(max_src_diff, d)
            st8 = "FAIL" if max_src_diff >= 1.0 else ("NOT_RUN" if compared_source_cells == 0 or missing_source_cells else "PASS")
            _record_execution(
                conn,
                control_id="CTRL-08",
                ticker=ticker,
                calendar_quarter=latest_q,
                period_end_date=latest_end,
                accession_number=accn,
                filing_url=f_url,
                executed_at=executed_at,
                expected_result="Source standardized_financials == financial_ratios (< $1.00)",
                actual_result=f"Max source-to-output diff ${max_src_diff:,.4f}; compared {compared_source_cells} cells, {missing_source_cells} missing",
                variance_value=round(max_src_diff, 4) if compared_source_cells else None,
                variance_pct=0.0 if compared_source_cells > 0 and max_src_diff < 1.0 else None,
                status=st8,
                supporting_evidence=f"Compared {checked_cols} between standardized_financials and financial_ratios across {len(sub_q)} quarters.",
                exception_description=None if st8 == "PASS" else f"Source-to-output drift or incomplete comparison; max variance ${max_src_diff:,.2f}, missing cells {missing_source_cells}.",
                severity="High",
            )
            _tally(st8)

    return {
        "executions": exec_count,
        "passes": passes,
        "warns": warns,
        "fails": fails,
        "not_runs": not_runs,
        "tie_out_rows": tie_out_rows,
    }


def update_exception_status(
    exception_id: int,
    exception_status: str,
    investigation_notes: str = "",
    resolution_notes: str = "",
    changed_by: str = "User-entered; identity not authenticated",
    db_path: Path = DB_PATH,
) -> None:
    """Update an exception and append its before/after values to the change history."""
    if exception_status == "In Review":
        exception_status = "Under Investigation"  # retain the existing SQLite status value
    valid_statuses = {"Open", "Under Investigation", "Resolved", "Accepted"}
    if exception_status not in valid_statuses:
        raise ValueError(f"Invalid exception_status {exception_status!r}; expected one of {valid_statuses}")
    now_iso = datetime.now(timezone.utc).isoformat()
    resolved_at = now_iso if exception_status in ("Resolved", "Accepted") else None
    with db_session(db_path) as conn:
        existing = conn.execute(
            """SELECT exception_status, investigation_notes, resolution_notes
               FROM control_exceptions WHERE exception_id = ?;""",
            (exception_id,),
        ).fetchone()
        if existing is None:
            raise ValueError(f"Unknown exception_id {exception_id}")
        conn.execute(
            """INSERT INTO control_exception_history (
                   exception_id, changed_at, changed_by, old_status, new_status,
                   old_investigation_notes, new_investigation_notes,
                   old_resolution_notes, new_resolution_notes
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);""",
            (
                exception_id,
                now_iso,
                changed_by.strip() or "User-entered; identity not authenticated",
                str(existing[0]),
                exception_status,
                str(existing[1] or ""),
                investigation_notes,
                str(existing[2] or ""),
                resolution_notes,
            ),
        )
        conn.execute(
            """
            UPDATE control_exceptions
            SET exception_status = ?,
                investigation_notes = ?,
                resolution_notes = ?,
                updated_at = ?,
                resolved_at = COALESCE(?, resolved_at)
            WHERE exception_id = ?;
            """,
            (exception_status, investigation_notes, resolution_notes, now_iso, resolved_at, exception_id),
        )


def submit_review_decision(
    entity_type: str,
    entity_id: int,
    ticker: str,
    calendar_quarter: str | None,
    prepared_by: str,
    reviewed_by: str,
    review_comments: str,
    approval_status: str,
    db_path: Path = DB_PATH,
) -> None:
    """Persist an explicit human reviewer sign-off decision (never automated)."""
    valid_entities = {"control_execution", "control_exception", "checklist_evidence"}
    valid_approvals = {"Pending Review", "Approved", "Changes Requested", "Rejected"}
    if entity_type not in valid_entities:
        raise ValueError(f"Invalid entity_type {entity_type!r}")
    if approval_status not in valid_approvals:
        raise ValueError(f"Invalid approval_status {approval_status!r}")
    if approval_status == "Approved" and not reviewed_by.strip():
        raise ValueError("Reviewer name (reviewed_by) is required before marking a control Approved.")

    now_iso = datetime.now(timezone.utc).isoformat()
    review_date = now_iso[:10] if reviewed_by.strip() else ""
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO review_documentation (
                entity_type, entity_id, ticker, calendar_quarter,
                prepared_by, reviewed_by, review_date, review_comments,
                approval_status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(entity_type, entity_id) DO UPDATE SET
                prepared_by = excluded.prepared_by,
                reviewed_by = excluded.reviewed_by,
                review_date = excluded.review_date,
                review_comments = excluded.review_comments,
                approval_status = excluded.approval_status,
                updated_at = excluded.updated_at;
            """,
            (
                entity_type,
                entity_id,
                ticker,
                calendar_quarter,
                prepared_by.strip(),
                reviewed_by.strip(),
                review_date,
                review_comments.strip(),
                approval_status,
                now_iso,
            ),
        )
