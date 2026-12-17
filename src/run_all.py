"""End-to-end Finance OS analytical pipeline orchestrator."""

from __future__ import annotations

from src.analytics.fpa import build_fpa_outputs
from src.analytics.ratios import compute_financial_ratios
from src.analytics.statements import validate_gaap_identities
from src.config import DB_PATH
from src.controls.checklist import populate_checklist_evidence
from src.controls.framework import run_internal_controls
from src.disclosures.benchmarking import build_peer_disclosure_benchmarks
from src.disclosures.footnotes import extract_and_store_footnotes
from src.disclosures.mda import extract_and_store_mda
from src.econometrics.forecasting import run_quantitative_forecasting
from src.econometrics.panel_models import run_econometric_suite
from src.ingestion.pipeline import run_ingestion
from src.ingestion.sec_documents import SECDocumentFetcher
from src.risk.anomaly_detection import detect_statistical_anomalies
from src.risk.monte_carlo import run_monte_carlo_suite
from src.storage.db import read_table, write_dataframe
from src.storage.standardizer import run_standardization_and_load


def run_disclosure_and_control_pipeline(fetch_documents: bool = False) -> dict[str, int]:
    """Run SEC document retrieval (optional), footnote/MD&A extraction, benchmarking, controls, and checklist."""
    summary: dict[str, int] = {}
    if fetch_documents:
        fetched = SECDocumentFetcher().fetch_batch(limit_10k=2, limit_10q=2)
        summary["filing_documents_processed"] = len(fetched)

    fn_stats = extract_and_store_footnotes(db_path=DB_PATH)
    mda_stats = extract_and_store_mda(db_path=DB_PATH)
    peer_stats = build_peer_disclosure_benchmarks(db_path=DB_PATH)
    ctrl_stats = run_internal_controls(db_path=DB_PATH)
    chk_stats = populate_checklist_evidence(db_path=DB_PATH)

    summary["extracted_disclosures"] = fn_stats["disclosures_stored"]
    summary["mda_sections"] = mda_stats["mda_stored"]
    summary["mda_financial_references"] = mda_stats["references_stored"]
    summary["peer_disclosure_comparisons"] = peer_stats["comparisons_stored"]
    summary["control_executions"] = ctrl_stats["executions"]
    summary["reconciliation_results"] = ctrl_stats["tie_out_rows"]
    summary["disclosure_evidence"] = chk_stats["evidence_rows"]
    return summary


def run_full_analytics_pipeline(
    force_refresh: bool = False,
    include_disclosures: bool = True,
    fetch_documents: bool = False,
) -> dict[str, int]:
    """Run ingestion, standardization, analytics, FP&A, econometrics, forecasting, risk, and SEC disclosure/control modules."""
    logs = run_ingestion(force_refresh=force_refresh)
    counts = run_standardization_and_load(ingestion_logs=logs, db_path=DB_PATH)

    panel_df = read_table("panel_dataset", db_path=DB_PATH)

    # Phase 5: Financial Statement Analytics
    gaap_checks_df = validate_gaap_identities(panel_df)
    ratios_df = compute_financial_ratios(panel_df)

    # Phase 6: FP&A Module
    fpa_rolling_df, fpa_variance_df, fpa_accuracy_df, fpa_sensitivity_df = build_fpa_outputs(ratios_df)

    # Phase 7: Econometric Models, Diagnostics, and Quantitative Forecasting
    econ_outputs = run_econometric_suite(panel_df, ratios_df)
    fc_eval_df, fc_series_df = run_quantitative_forecasting(panel_df, ratios_df)

    # Phase 8: Monte Carlo Risk & Anomaly Detection
    mc_summary_df, mc_stress_df = run_monte_carlo_suite(ratios_df, n_sims=2000)
    anomalies_df = detect_statistical_anomalies(ratios_df)

    analytical_tables = {
        "gaap_reconciliation_checks": gaap_checks_df,
        "financial_ratios": ratios_df,
        "fpa_rolling_forecasts": fpa_rolling_df,
        "fpa_budget_variances": fpa_variance_df,
        "fpa_forecast_accuracy": fpa_accuracy_df,
        "fpa_sensitivity_grid": fpa_sensitivity_df,
        "econometric_coefficients": econ_outputs["panel_coefficients"],
        "econometric_hausman_tests": econ_outputs["hausman_tests"],
        "econometric_vif": econ_outputs["vif_results"],
        "econometric_diagnostics": econ_outputs["diagnostics"],
        "econometric_stationarity": econ_outputs["stationarity_tests"],
        "forecast_evaluations": fc_eval_df,
        "forecast_series": fc_series_df,
        "risk_monte_carlo_summary": mc_summary_df,
        "risk_stress_scenarios": mc_stress_df,
        "statistical_anomalies": anomalies_df,
    }

    for name, df in analytical_tables.items():
        if not df.empty:
            write_dataframe(df, name, db_path=DB_PATH, if_exists="replace")
        counts[name] = int(len(df))

    if include_disclosures:
        counts.update(run_disclosure_and_control_pipeline(fetch_documents=fetch_documents))

    return counts


if __name__ == "__main__":
    summary = run_full_analytics_pipeline(force_refresh=False)
    for tbl, cnt in summary.items():
        print(f"{tbl}: {cnt} rows")
