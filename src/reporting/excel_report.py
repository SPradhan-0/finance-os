"""Institutional Excel Online-compatible workbook generator with live Excel formulas."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd

from src.config import DB_PATH, OUTPUTS_DIR
from src.storage.db import read_table


HEADER_FILL = PatternFill("solid", fgColor="0F172A")
SUBHEADER_FILL = PatternFill("solid", fgColor="1E293B")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
ACCENT_FILL = PatternFill("solid", fgColor="EFF6FF")
SIM_NOTE_FILL = PatternFill("solid", fgColor="FEF3C7")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="0F172A")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _style_sheet_title(ws: openpyxl.worksheet.worksheet.Worksheet, title: str, subtitle: str) -> int:
    ws["A1"] = title
    ws["A1"].font = TITLE_FONT
    ws["A2"] = subtitle
    ws["A2"].font = SUBTITLE_FONT
    ws.views.sheetView[0].showGridLines = True
    return 4


def _write_table(
    ws: openpyxl.worksheet.worksheet.Worksheet,
    df: pd.DataFrame,
    start_row: int,
    headers: list[str] | None = None,
    number_formats: dict[int, str] | None = None,
) -> int:
    cols = headers or list(df.columns)
    for col_idx, h in enumerate(cols, start=1):
        cell = ws.cell(row=start_row, column=col_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[start_row].height = 24

    r_idx = start_row + 1
    for i, row in enumerate(df.itertuples(index=False)):
        fill = ZEBRA_FILL if i % 2 == 1 else PatternFill(fill_type=None)
        for c_idx, val in enumerate(row, start=1):
            clean_val = None if pd.isna(val) else val
            cell = ws.cell(row=r_idx, column=c_idx, value=clean_val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if fill.fill_type:
                cell.fill = fill
            if number_formats and c_idx in number_formats and clean_val is not None:
                cell.number_format = number_formats[c_idx]
        r_idx += 1
    return r_idx


def _autosize_columns(ws: openpyxl.worksheet.worksheet.Worksheet, min_w: int = 11, max_w: int = 38) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val_str = str(cell.value or "")
            if val_str.startswith("="):
                val_str = "123,456.78"
            max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(min_w, min(max_w, max_len + 3))


def generate_excel_report(
    db_path: Path = DB_PATH,
    output_path: Path | None = None,
) -> Path:
    """Generate the multi-sheet institutional Excel Online workbook with live formulas."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    dest = output_path or (OUTPUTS_DIR / "Finance_OS_Report.xlsx")

    std_q = read_table("standardized_financials", db_path=db_path)
    ratios = read_table("financial_ratios", db_path=db_path)
    fpa_roll = read_table("fpa_rolling_forecasts", db_path=db_path)
    fpa_var = read_table("fpa_budget_variances", db_path=db_path)
    fpa_sens = read_table("fpa_sensitivity_grid", db_path=db_path)
    econ_coefs = read_table("econometric_coefficients", db_path=db_path)
    econ_hausman = read_table("econometric_hausman_tests", db_path=db_path)
    econ_diag = read_table("econometric_diagnostics", db_path=db_path)
    mc_sum = read_table("risk_monte_carlo_summary", db_path=db_path)
    mc_stress = read_table("risk_stress_scenarios", db_path=db_path)
    audit = read_table("data_quality_audit", db_path=db_path)
    logs = read_table("ingestion_log", db_path=db_path)

    wb = openpyxl.Workbook()
    # Remove default sheet later or rename it
    ws_exec = wb.active
    ws_exec.title = "Executive_Summary"

    # ------------------------------------------------------------------
    # 1. Executive Summary (with live Excel formulas for Margins, FCF, Sums, Averages)
    # ------------------------------------------------------------------
    r0 = _style_sheet_title(
        ws_exec,
        "Finance OS — Institutional Financial Intelligence Report",
        "Trailing Twelve Months (TTM) Reported GAAP Summary across Consumer Staples & Technology (USD Millions)",
    )
    ttm = (
        ratios.sort_values("calendar_quarter")
        .groupby("ticker", as_index=False)
        .tail(4)
        .groupby(["ticker", "company_name", "sector"], as_index=False)
        .agg(
            rev_m=("revenue", lambda x: x.sum() / 1e6),
            opinc_m=("operating_income", lambda x: x.sum() / 1e6),
            ni_m=("net_income", lambda x: x.sum() / 1e6),
            ocf_m=("operating_cash_flow", lambda x: x.sum() / 1e6),
            capex_m=("capex", lambda x: x.sum() / 1e6),
            roic_pct=("roic_pct", lambda x: x.iloc[-1] / 100.0 if pd.notna(x.iloc[-1]) else None),
        )
    )
    exec_headers = [
        "Ticker",
        "Company Name",
        "Sector",
        "TTM Revenue ($M)",
        "TTM Op. Income ($M)",
        "TTM Net Income ($M)",
        "TTM Operating CF ($M)",
        "TTM CapEx ($M)",
        "TTM Free Cash Flow ($M) [Formula]",
        "Operating Margin [Formula]",
        "Net Margin [Formula]",
        "FCF Margin [Formula]",
        "ROIC (TTM)",
    ]
    for c_i, h in enumerate(exec_headers, start=1):
        cell = ws_exec.cell(row=r0, column=c_i, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws_exec.row_dimensions[r0].height = 28

    curr_r = r0 + 1
    first_data_r = curr_r
    for _, row in ttm.iterrows():
        ws_exec.cell(row=curr_r, column=1, value=row["ticker"])
        ws_exec.cell(row=curr_r, column=2, value=row["company_name"])
        ws_exec.cell(row=curr_r, column=3, value=row["sector"])
        ws_exec.cell(row=curr_r, column=4, value=round(row["rev_m"], 2))
        ws_exec.cell(row=curr_r, column=5, value=round(row["opinc_m"], 2))
        ws_exec.cell(row=curr_r, column=6, value=round(row["ni_m"], 2))
        ws_exec.cell(row=curr_r, column=7, value=round(row["ocf_m"], 2))
        ws_exec.cell(row=curr_r, column=8, value=round(row["capex_m"], 2))
        # Live Excel formulas
        ws_exec.cell(row=curr_r, column=9, value=f"=G{curr_r}-H{curr_r}")
        ws_exec.cell(row=curr_r, column=10, value=f"=IF(D{curr_r}=0,0,E{curr_r}/D{curr_r})")
        ws_exec.cell(row=curr_r, column=11, value=f"=IF(D{curr_r}=0,0,F{curr_r}/D{curr_r})")
        ws_exec.cell(row=curr_r, column=12, value=f"=IF(D{curr_r}=0,0,I{curr_r}/D{curr_r})")
        ws_exec.cell(row=curr_r, column=13, value=round(row["roic_pct"], 4) if pd.notna(row["roic_pct"]) else None)

        for c_i in range(1, 14):
            cell = ws_exec.cell(row=curr_r, column=c_i)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if 4 <= c_i <= 9:
                cell.number_format = "#,##0.0"
            elif 10 <= c_i <= 13:
                cell.number_format = "0.0%"
        curr_r += 1

    last_data_r = curr_r - 1
    # Universe Total / Average row with live =SUM and =AVERAGE
    ws_exec.cell(row=curr_r, column=1, value="UNIVERSE TOTAL / AVG").font = BOLD_FONT
    for c_i in range(4, 10):
        col_l = get_column_letter(c_i)
        cell = ws_exec.cell(row=curr_r, column=c_i, value=f"=SUM({col_l}{first_data_r}:{col_l}{last_data_r})")
        cell.font = BOLD_FONT
        cell.fill = ACCENT_FILL
        cell.border = THIN_BORDER
        cell.number_format = "#,##0.0"
    for c_i in range(10, 14):
        col_l = get_column_letter(c_i)
        cell = ws_exec.cell(row=curr_r, column=c_i, value=f"=AVERAGE({col_l}{first_data_r}:{col_l}{last_data_r})")
        cell.font = BOLD_FONT
        cell.fill = ACCENT_FILL
        cell.border = THIN_BORDER
        cell.number_format = "0.0%"

    ws_exec.freeze_panes = "D5"
    _autosize_columns(ws_exec)

    # ------------------------------------------------------------------
    # 2. Standardized Quarterly Statements (with Live Formulas for Margins, FCF, BS Check)
    # ------------------------------------------------------------------
    ws_std = wb.create_sheet("Standardized_Statements")
    r0 = _style_sheet_title(
        ws_std,
        "Standardized Quarterly Financial Statements (SEC EDGAR XBRL)",
        "Values in USD Millions; Gross Margin, Operating Margin, Free Cash Flow, and Balance Sheet Check computed via live Excel formulas",
    )
    std_cols = [
        "ticker", "calendar_quarter", "period_end_date", "period_type",
        "revenue", "cost_of_revenue", "gross_profit", "operating_income",
        "net_income", "total_assets", "total_liabilities", "stockholders_equity",
        "operating_cash_flow", "capex",
    ]
    std_disp = std_q[std_cols].sort_values(["ticker", "calendar_quarter"]).copy()
    for c in std_cols[4:]:
        std_disp[c] = (std_disp[c] / 1e6).round(2)

    std_headers = [
        "Ticker", "Quarter", "Period End", "Period Type",
        "Revenue ($M)", "COGS ($M)", "Gross Profit ($M)", "Op. Income ($M)",
        "Net Income ($M)", "Total Assets ($M)", "Total Liab ($M)", "Equity ($M)",
        "Operating CF ($M)", "CapEx ($M)",
        "Gross Margin [Formula]", "Op. Margin [Formula]", "FCF ($M) [Formula]", "BS Diff ($M) [Formula]",
    ]
    for c_i, h in enumerate(std_headers, start=1):
        cell = ws_std.cell(row=r0, column=c_i, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws_std.row_dimensions[r0].height = 26

    rr = r0 + 1
    for i, row in enumerate(std_disp.itertuples(index=False)):
        for c_i, val in enumerate(row, start=1):
            c = ws_std.cell(row=rr, column=c_i, value=None if pd.isna(val) else val)
            c.font = BODY_FONT
            c.border = THIN_BORDER
            if c_i >= 5:
                c.number_format = "#,##0.0"
        # Live formulas
        f_gm = ws_std.cell(row=rr, column=15, value=f"=IF(E{rr}=0,0,G{rr}/E{rr})")
        f_om = ws_std.cell(row=rr, column=16, value=f"=IF(E{rr}=0,0,H{rr}/E{rr})")
        f_fcf = ws_std.cell(row=rr, column=17, value=f"=M{rr}-N{rr}")
        f_bs = ws_std.cell(row=rr, column=18, value=f"=J{rr}-K{rr}-L{rr}")
        for fc, nf in ((f_gm, "0.0%"), (f_om, "0.0%"), (f_fcf, "#,##0.0"), (f_bs, "#,##0.0")):
            fc.font = BODY_FONT
            fc.border = THIN_BORDER
            fc.number_format = nf
        rr += 1
    ws_std.freeze_panes = "C5"
    _autosize_columns(ws_std)

    # ------------------------------------------------------------------
    # 3. Financial Ratios & DuPont
    # ------------------------------------------------------------------
    ws_rat = wb.create_sheet("Financial_Ratios")
    r0 = _style_sheet_title(
        ws_rat,
        "Financial Ratios, DuPont Decomposition & Earnings Quality",
        "Computed from standardized GAAP actuals; DuPont ROE Check = Net Margin * Asset Turnover * Equity Multiplier",
    )
    rat_cols = [
        "ticker", "calendar_quarter", "revenue_yoy_pct", "gross_margin_pct",
        "operating_margin_pct", "net_margin_pct", "fcf_margin_pct",
        "current_ratio", "quick_ratio", "debt_to_equity", "net_debt_to_ebitda",
        "roa_pct", "roe_pct", "roic_pct",
        "dupont_net_margin", "dupont_asset_turnover", "dupont_equity_multiplier",
        "capex_intensity_pct", "accruals_ratio",
    ]
    rat_disp = ratios[[c for c in rat_cols if c in ratios.columns]].sort_values(["ticker", "calendar_quarter"]).copy()
    next_r = _write_table(
        ws_rat,
        rat_disp.round(4),
        start_row=r0,
        number_formats={i: "0.00" for i in range(3, len(rat_disp.columns) + 1)},
    )
    ws_rat.freeze_panes = "C5"
    _autosize_columns(ws_rat)

    # ------------------------------------------------------------------
    # 4. Benchmarking (with Live =AVERAGE, =MIN, =MAX, =RANK)
    # ------------------------------------------------------------------
    ws_bench = wb.create_sheet("Benchmarking")
    r0 = _style_sheet_title(
        ws_bench,
        "Cross-Industry Peer Benchmarking (Trailing 4Q Averages)",
        "Live Excel RANK, AVERAGE, MIN, and MAX formulas across all 6 companies",
    )
    bench_df = (
        ratios.sort_values("calendar_quarter")
        .groupby(["ticker", "sector"], as_index=False)
        .tail(4)
        .groupby(["ticker", "sector"], as_index=False)
        .agg(
            rev_yoy=("revenue_yoy_pct", "mean"),
            op_margin=("operating_margin_pct", "mean"),
            fcf_margin=("fcf_margin_pct", "mean"),
            roic=("roic_pct", "mean"),
            capex_int=("capex_intensity_pct", "mean"),
        )
    )
    b_headers = [
        "Ticker", "Sector", "Rev Growth YoY (%)", "Op Margin (%)",
        "FCF Margin (%)", "ROIC (%)", "CapEx Intensity (%)",
        "Op Margin Rank [Formula]", "ROIC Rank [Formula]",
    ]
    for c_i, h in enumerate(b_headers, start=1):
        c = ws_bench.cell(row=r0, column=c_i, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.border = THIN_BORDER
    br = r0 + 1
    b_start = br
    b_end = br + len(bench_df) - 1
    for _, row in bench_df.iterrows():
        ws_bench.cell(row=br, column=1, value=row["ticker"])
        ws_bench.cell(row=br, column=2, value=row["sector"])
        ws_bench.cell(row=br, column=3, value=round(row["rev_yoy"], 2))
        ws_bench.cell(row=br, column=4, value=round(row["op_margin"], 2))
        ws_bench.cell(row=br, column=5, value=round(row["fcf_margin"], 2))
        ws_bench.cell(row=br, column=6, value=round(row["roic"], 2))
        ws_bench.cell(row=br, column=7, value=round(row["capex_int"], 2))
        ws_bench.cell(row=br, column=8, value=f"=RANK(D{br},$D${b_start}:$D${b_end})")
        ws_bench.cell(row=br, column=9, value=f"=RANK(F{br},$F${b_start}:$F${b_end})")
        for c_i in range(1, 10):
            cell = ws_bench.cell(row=br, column=c_i)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if 3 <= c_i <= 7:
                cell.number_format = "0.00"
        br += 1

    for label, fn in (("Peer Average", "AVERAGE"), ("Peer Min", "MIN"), ("Peer Max", "MAX")):
        ws_bench.cell(row=br, column=1, value=label).font = BOLD_FONT
        for c_i in range(3, 8):
            col_l = get_column_letter(c_i)
            c = ws_bench.cell(row=br, column=c_i, value=f"={fn}({col_l}{b_start}:{col_l}{b_end})")
            c.font = BOLD_FONT
            c.fill = ACCENT_FILL
            c.border = THIN_BORDER
            c.number_format = "0.00"
        br += 1
    _autosize_columns(ws_bench)

    # ------------------------------------------------------------------
    # 5. FP&A Forecasts & Scenario Assumptions (Clearly Flagged Simulated)
    # ------------------------------------------------------------------
    ws_fpa = wb.create_sheet("FPA_Forecasts")
    r0 = _style_sheet_title(
        ws_fpa,
        "FP&A Rolling 4-Quarter Forecasts (Base / Bull / Bear)",
        "NOTICE: Rows with is_simulated = 1 represent hypothetical FP&A model projections strictly separated from GAAP actuals ($M)",
    )
    ws_fpa.cell(row=3, column=1, value="SIMULATED ASSUMPTIONS SEPARATED FROM GAAP ACTUALS").fill = SIM_NOTE_FILL
    fpa_disp = fpa_roll.copy()
    for c in ("revenue", "gross_profit", "operating_income", "net_income", "operating_cash_flow", "capex", "free_cash_flow"):
        if c in fpa_disp.columns:
            fpa_disp[c] = (fpa_disp[c] / 1e6).round(2)
    fpa_cols = [
        "ticker", "calendar_quarter", "scenario", "record_type", "is_simulated",
        "revenue", "operating_income", "free_cash_flow",
        "assumed_rev_growth_pct", "assumed_op_margin_pct",
    ]
    _write_table(
        ws_fpa,
        fpa_disp[fpa_cols],
        start_row=r0,
        number_formats={6: "#,##0.0", 7: "#,##0.0", 8: "#,##0.0", 9: "0.00", 10: "0.00"},
    )
    ws_fpa.freeze_panes = "C5"
    _autosize_columns(ws_fpa)

    # ------------------------------------------------------------------
    # 6. Budget vs Actual Variance Analysis (Live Variance Formulas)
    # ------------------------------------------------------------------
    ws_var = wb.create_sheet("Variance_Analysis")
    r0 = _style_sheet_title(
        ws_var,
        "FP&A Simulated Budget vs Reported GAAP Actual Variance Analysis ($M)",
        "Variances and Favorable/Unfavorable indicators computed via live Excel formulas",
    )
    var_sub = fpa_var[["ticker", "calendar_quarter", "budget_revenue", "actual_revenue", "budget_operating_income", "actual_operating_income"]].copy()
    for c in ("budget_revenue", "actual_revenue", "budget_operating_income", "actual_operating_income"):
        var_sub[c] = (var_sub[c] / 1e6).round(2)
    v_headers = [
        "Ticker", "Quarter", "Simulated Budget Rev ($M)", "GAAP Actual Rev ($M)",
        "Rev Variance ($M) [Formula]", "Rev Variance (%) [Formula]", "Rev Status [Formula]",
        "Simulated Budget OpInc ($M)", "GAAP Actual OpInc ($M)", "OpInc Variance ($M) [Formula]",
    ]
    for c_i, h in enumerate(v_headers, start=1):
        c = ws_var.cell(row=r0, column=c_i, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.border = THIN_BORDER
    vr = r0 + 1
    for row in var_sub.itertuples(index=False):
        ws_var.cell(row=vr, column=1, value=row.ticker)
        ws_var.cell(row=vr, column=2, value=row.calendar_quarter)
        ws_var.cell(row=vr, column=3, value=row.budget_revenue)
        ws_var.cell(row=vr, column=4, value=row.actual_revenue)
        ws_var.cell(row=vr, column=5, value=f"=D{vr}-C{vr}")
        ws_var.cell(row=vr, column=6, value=f"=IF(C{vr}=0,0,(D{vr}-C{vr})/C{vr})")
        ws_var.cell(row=vr, column=7, value=f'=IF(D{vr}>=C{vr},"Favorable","Unfavorable")')
        ws_var.cell(row=vr, column=8, value=row.budget_operating_income)
        ws_var.cell(row=vr, column=9, value=None if pd.isna(row.actual_operating_income) else row.actual_operating_income)
        ws_var.cell(row=vr, column=10, value=f"=I{vr}-H{vr}")
        for c_i in range(1, 11):
            cell = ws_var.cell(row=vr, column=c_i)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c_i in (3, 4, 5, 8, 9, 10):
                cell.number_format = "#,##0.0"
            elif c_i == 6:
                cell.number_format = "0.0%"
        vr += 1
    ws_var.freeze_panes = "C5"
    _autosize_columns(ws_var)

    # ------------------------------------------------------------------
    # 7. Scenario Assumptions & Sensitivity Matrix
    # ------------------------------------------------------------------
    ws_sc = wb.create_sheet("Scenario_Sensitivity")
    r0 = _style_sheet_title(
        ws_sc,
        "2D Sensitivity Grid: Revenue Growth vs Operating Margin Shocks ($M)",
        "Simulated forward 1-year Operating Income and Free Cash Flow sensitivity across parameter shocks",
    )
    sens_disp = fpa_sens.copy()
    for c in ("projected_annual_revenue", "projected_annual_opinc", "projected_annual_fcf"):
        sens_disp[c] = (sens_disp[c] / 1e6).round(2)
    _write_table(ws_sc, sens_disp, start_row=r0)
    _autosize_columns(ws_sc)

    # ------------------------------------------------------------------
    # 8. Econometrics & Diagnostics
    # ------------------------------------------------------------------
    ws_econ = wb.create_sheet("Econometrics_Results")
    r0 = _style_sheet_title(
        ws_econ,
        "Econometric Panel Results, Hausman Tests & Diagnostics",
        "Observational associations (non-causal) across Pooled OLS, Entity FE, Random Effects, and Two-Way FE",
    )
    r_next = _write_table(ws_econ, econ_coefs, start_row=r0)
    r_next += 2
    ws_econ.cell(row=r_next - 1, column=1, value="Hausman Specification Tests (FE vs RE)").font = BOLD_FONT
    r_next = _write_table(ws_econ, econ_hausman, start_row=r_next)
    r_next += 2
    ws_econ.cell(row=r_next - 1, column=1, value="Residual Diagnostic Tests").font = BOLD_FONT
    _write_table(ws_econ, econ_diag, start_row=r_next)
    _autosize_columns(ws_econ)

    # ------------------------------------------------------------------
    # 9. Monte Carlo Risk & Stress Scenarios
    # ------------------------------------------------------------------
    ws_mc = wb.create_sheet("Monte_Carlo_Risk")
    r0 = _style_sheet_title(
        ws_mc,
        "Monte Carlo Simulation (2,000 Iterations) & Stress Testing ($M)",
        "Stochastic forward 1Y distributions under disclosed Normal-Cholesky distributional assumptions",
    )
    mc_disp = mc_stress.copy()
    for c in ("mean", "std", "p05", "p25", "p50", "p75", "p95"):
        mc_disp[c] = (mc_disp[c] / 1e6).round(2)
    _write_table(ws_mc, mc_disp, start_row=r0)
    _autosize_columns(ws_mc)

    # ------------------------------------------------------------------
    # 10. Data Sources & Quality Audit
    # ------------------------------------------------------------------
    ws_src = wb.create_sheet("Data_Sources_Audit")
    r0 = _style_sheet_title(
        ws_src,
        "Data Quality Audit & Public Source Provenance",
        "Exact SEC EDGAR, FRED, and yfinance source URLs, retrieval timestamps, and completeness metrics",
    )
    r_next = _write_table(ws_src, audit, start_row=r0)
    r_next += 2
    ws_src.cell(row=r_next - 1, column=1, value="Ingestion Audit Log").font = BOLD_FONT
    _write_table(ws_src, logs, start_row=r_next)
    _autosize_columns(ws_src)

    wb.save(dest)
    return dest


if __name__ == "__main__":
    out = generate_excel_report()
    print(f"Generated Excel workbook: {out} ({out.stat().st_size:,} bytes)")
