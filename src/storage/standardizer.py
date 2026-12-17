"""Data standardization, XBRL extraction, fiscal-calendar alignment, and SQLite loading."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd

from src.config import (
    CompanyConfig,
    DB_PATH,
    MacroSeriesConfig,
    RAW_FRED_DIR,
    RAW_MARKET_DIR,
    RAW_SEC_DIR,
    get_companies,
    get_macro_series,
)
from src.storage.db import init_schema, upsert_dataframe, write_dataframe
from src.storage.xbrl_mapping import (
    CANONICAL_COLUMNS,
    CANONICAL_XBRL_SPECS,
    CanonicalItemSpec,
    TAG_TO_SPEC,
)


VALID_FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A"}


def _to_calendar_quarter(end_date_str: str) -> tuple[int, str]:
    """Align fiscal period end date to calendar quarter via 45-day midpoint rule."""
    dt = datetime.strptime(end_date_str, "%Y-%m-%d")
    mid = dt - timedelta(days=45)
    q = (mid.month - 1) // 3 + 1
    return mid.year, f"{mid.year}Q{q}"


def _extract_raw_facts_for_company(
    company: CompanyConfig, raw_sec_dir: Path = RAW_SEC_DIR
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract matched us-gaap XBRL facts and filing metadata from raw SEC JSON files."""
    facts_path = raw_sec_dir / f"{company.ticker}_companyfacts.json"
    subs_path = raw_sec_dir / f"{company.ticker}_submissions.json"

    if not facts_path.exists():
        raise FileNotFoundError(f"Missing SEC companyfacts file: {facts_path}")

    with open(facts_path, "r", encoding="utf-8") as fh:
        facts_json = json.load(fh)

    us_gaap = facts_json.get("facts", {}).get("us-gaap", {})
    rows: list[dict[str, Any]] = []
    source_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{company.cik.zfill(10)}.json"

    for tag, tag_payload in us_gaap.items():
        if tag not in TAG_TO_SPEC:
            continue
        spec, prio = TAG_TO_SPEC[tag]
        units_dict = tag_payload.get("units", {})
        unit_obs = units_dict.get(spec.unit_type, [])
        if not unit_obs and spec.unit_type == "USD":
            # Fallback if currency unit key varies slightly
            for uk, uv in units_dict.items():
                if uk.upper() == "USD":
                    unit_obs = uv
                    break

        for obs in unit_obs:
            form = str(obs.get("form", "")).strip()
            if form not in VALID_FORMS:
                continue
            end_d = obs.get("end")
            val = obs.get("val")
            if end_d is None or val is None:
                continue
            start_d = obs.get("start")
            duration_days = None
            if start_d is not None:
                try:
                    duration_days = (
                        datetime.strptime(end_d, "%Y-%m-%d")
                        - datetime.strptime(start_d, "%Y-%m-%d")
                    ).days
                except ValueError:
                    continue

            rows.append(
                {
                    "ticker": company.ticker,
                    "taxonomy": "us-gaap",
                    "tag": tag,
                    "tag_priority": prio,
                    "canonical_item": spec.canonical_name,
                    "statement_type": spec.statement_type,
                    "fact_nature": spec.fact_nature,
                    "unit": spec.unit_type,
                    "val": float(abs(val) if spec.positive_only_abs else val),
                    "accn": obs.get("accn"),
                    "fy": obs.get("fy"),
                    "fp": obs.get("fp"),
                    "form": form,
                    "filed": obs.get("filed"),
                    "start_date": start_d,
                    "end_date": end_d,
                    "duration_days": duration_days,
                    "frame": obs.get("frame"),
                    "source_url": source_url,
                }
            )

    facts_df = pd.DataFrame(rows)

    filings_rows: list[dict[str, Any]] = []
    if subs_path.exists():
        with open(subs_path, "r", encoding="utf-8") as fh:
            subs_json = json.load(fh)
        recent = subs_json.get("filings", {}).get("recent", {})
        accns = recent.get("accessionNumber", [])
        forms = recent.get("form", [])
        filing_dates = recent.get("filingDate", [])
        report_dates = recent.get("reportDate", [])
        primary_docs = recent.get("primaryDocument", [])
        for accn, frm, fdate, rdate, pdoc in zip(
            accns, forms, filing_dates, report_dates, primary_docs
        ):
            if frm in VALID_FORMS:
                filings_rows.append(
                    {
                        "ticker": company.ticker,
                        "accession_number": accn,
                        "form": frm,
                        "filing_date": fdate,
                        "report_date": rdate,
                        "primary_document": pdoc,
                    }
                )
    filings_df = pd.DataFrame(filings_rows)
    return facts_df, filings_df


def _pick_best_obs(df_sub: pd.DataFrame) -> pd.Series:
    """Pick the highest-priority tag, and for that tag, the latest filing."""
    df_sorted = df_sub.sort_values(
        by=["tag_priority", "filed", "accn"],
        ascending=[True, False, False],
    )
    return df_sorted.iloc[0]


def _resolve_duration_quarterly(df_item: pd.DataFrame, spec: CanonicalItemSpec) -> pd.DataFrame:
    """Resolve standalone quarterly observations from direct 3M and YTD differencing."""
    if df_item.empty:
        return pd.DataFrame(columns=["end_date", "val", "tag", "filed", "form", "period_type"])

    # Direct 3-month observations (65 to 115 days)
    q3m = df_item[(df_item["duration_days"] >= 65) & (df_item["duration_days"] <= 115)].copy()
    direct_records: dict[str, dict[str, Any]] = {}
    if not q3m.empty:
        for end_d, grp in q3m.groupby("end_date"):
            best = _pick_best_obs(grp)
            direct_records[str(end_d)] = {
                "end_date": str(end_d),
                "val": float(best["val"]),
                "tag": str(best["tag"]),
                "filed": str(best["filed"]),
                "form": str(best["form"]),
                "period_type": "reported_3m",
            }

    # Build YTD table (1M-12M buckets sharing fiscal year start_date)
    ytd_candidates = df_item[
        (df_item["duration_days"] >= 65) & (df_item["duration_days"] <= 395)
    ].copy()
    if ytd_candidates.empty:
        return pd.DataFrame(list(direct_records.values()))

    # Deduplicate YTD by (start_date, end_date) picking highest priority / latest filing
    ytd_rows: list[dict[str, Any]] = []
    for (start_d, end_d), grp in ytd_candidates.groupby(["start_date", "end_date"]):
        best = _pick_best_obs(grp)
        ytd_rows.append(
            {
                "start_date": str(start_d),
                "end_date": str(end_d),
                "duration_days": int(best["duration_days"]),
                "val": float(best["val"]),
                "tag": str(best["tag"]),
                "filed": str(best["filed"]),
                "form": str(best["form"]),
            }
        )
    ytd_df = pd.DataFrame(ytd_rows)
    if ytd_df.empty:
        return pd.DataFrame(list(direct_records.values()))

    ytd_df["start_dt"] = pd.to_datetime(ytd_df["start_date"])
    ytd_df["end_dt"] = pd.to_datetime(ytd_df["end_date"])
    ytd_df = ytd_df.sort_values(["start_dt", "end_dt"]).reset_index(drop=True)

    # Derive missing quarterly values (especially Q2/Q3 cash flows and Q4 standalone)
    derived_records: dict[str, dict[str, Any]] = dict(direct_records)
    for idx, row in ytd_df.iterrows():
        end_d = row["end_date"]
        dur = row["duration_days"]
        if end_d in derived_records:
            continue
        if dur <= 115:
            derived_records[end_d] = {
                "end_date": end_d,
                "val": float(row["val"]),
                "tag": row["tag"],
                "filed": row["filed"],
                "form": row["form"],
                "period_type": "reported_3m",
            }
            continue

        # Look for a prior YTD observation with matching start_date (+/- 7 days)
        # whose end_date is 65 to 115 days before current end_date
        prior_matches = ytd_df[
            (ytd_df["start_dt"] - row["start_dt"]).abs().dt.days <= 7
        ]
        prior_matches = prior_matches[
            ((row["end_dt"] - prior_matches["end_dt"]).dt.days >= 65)
            & ((row["end_dt"] - prior_matches["end_dt"]).dt.days <= 115)
        ]
        if not prior_matches.empty:
            # Prefer matching tag AND original filing basis (filed within 150 days of end_date)
            # so later discontinued-operations restatements in comparative 10-Ks aren't mixed
            # with unrestated prior 10-Q YTD figures.
            if dur >= 335:
                orig_fy = ytd_candidates[
                    (ytd_candidates["start_date"] == row["start_date"])
                    & (ytd_candidates["end_date"] == end_d)
                ].copy()
                if not orig_fy.empty:
                    orig_fy["days_to_file"] = (
                        pd.to_datetime(orig_fy["filed"]) - pd.to_datetime(orig_fy["end_date"])
                    ).dt.days
                    orig_10k = orig_fy[orig_fy["days_to_file"] <= 150].sort_values(
                        ["tag_priority", "days_to_file"]
                    )
                    if not orig_10k.empty:
                        best_fy = orig_10k.iloc[0]
                        row_val = float(best_fy["val"])
                        row_tag = str(best_fy["tag"])
                        row_filed = str(best_fy["filed"])
                        row_form = str(best_fy["form"])
                    else:
                        row_val, row_tag, row_filed, row_form = float(row["val"]), row["tag"], row["filed"], row["form"]
                else:
                    row_val, row_tag, row_filed, row_form = float(row["val"]), row["tag"], row["filed"], row["form"]
            else:
                row_val, row_tag, row_filed, row_form = float(row["val"]), row["tag"], row["filed"], row["form"]

            same_tag = prior_matches[prior_matches["tag"] == row_tag]
            prev = same_tag.iloc[-1] if not same_tag.empty else prior_matches.iloc[-1]
            prev_val = float(prev["val"])
            if dur >= 335:
                orig_prev_df = ytd_candidates[
                    (ytd_candidates["start_date"] == row["start_date"])
                    & (ytd_candidates["end_date"] == prev["end_date"])
                    & (ytd_candidates["tag"] == row_tag)
                ].copy()
                if not orig_prev_df.empty:
                    orig_prev_df["days_to_file"] = (
                        pd.to_datetime(orig_prev_df["filed"]) - pd.to_datetime(orig_prev_df["end_date"])
                    ).dt.days
                    orig_p = orig_prev_df[orig_prev_df["days_to_file"] <= 150].sort_values("days_to_file")
                    if not orig_p.empty:
                        prev_val = float(orig_p.iloc[0]["val"])
            diff_val = row_val - prev_val
            ptype = "derived_q4" if dur >= 335 else "derived_ytd_diff"
            derived_records[end_d] = {
                "end_date": end_d,
                "val": diff_val,
                "tag": row_tag,
                "filed": row_filed,
                "form": row_form,
                "period_type": ptype,
            }

    if not derived_records:
        return pd.DataFrame(columns=["end_date", "val", "tag", "filed", "form", "period_type"])
    return pd.DataFrame(list(derived_records.values())).sort_values("end_date")


def _resolve_instant_quarterly(df_item: pd.DataFrame) -> pd.DataFrame:
    """Resolve point-in-time balance sheet observations per period end date."""
    if df_item.empty:
        return pd.DataFrame(columns=["end_date", "val", "tag", "filed", "form", "period_type"])
    rows: list[dict[str, Any]] = []
    for end_d, grp in df_item.groupby("end_date"):
        best = _pick_best_obs(grp)
        rows.append(
            {
                "end_date": str(end_d),
                "val": float(best["val"]),
                "tag": str(best["tag"]),
                "filed": str(best["filed"]),
                "form": str(best["form"]),
                "period_type": "instant",
            }
        )
    return pd.DataFrame(rows).sort_values("end_date")


def _resolve_annual(df_item: pd.DataFrame, spec: CanonicalItemSpec) -> pd.DataFrame:
    """Resolve annual 10-K observations."""
    if df_item.empty:
        return pd.DataFrame(columns=["end_date", "val", "tag", "filed", "form"])
    tenk = df_item[df_item["form"].isin({"10-K", "10-K/A"})].copy()
    if tenk.empty:
        return pd.DataFrame(columns=["end_date", "val", "tag", "filed", "form"])

    if spec.fact_nature == "duration":
        tenk = tenk[(tenk["duration_days"] >= 335) & (tenk["duration_days"] <= 395)]
    if tenk.empty:
        return pd.DataFrame(columns=["end_date", "val", "tag", "filed", "form"])

    rows: list[dict[str, Any]] = []
    for end_d, grp in tenk.groupby("end_date"):
        best = _pick_best_obs(grp)
        rows.append(
            {
                "end_date": str(end_d),
                "val": float(best["val"]),
                "tag": str(best["tag"]),
                "filed": str(best["filed"]),
                "form": str(best["form"]),
            }
        )
    return pd.DataFrame(rows).sort_values("end_date")


def build_standardized_financials(
    companies: list[CompanyConfig] | None = None,
    min_year: int = 2013,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build quarterly and annual standardized financials plus raw facts & filings."""
    companies = companies or get_companies()
    all_raw_facts: list[pd.DataFrame] = []
    all_filings: list[pd.DataFrame] = []
    quarterly_panels: list[pd.DataFrame] = []
    annual_panels: list[pd.DataFrame] = []

    for comp in companies:
        facts_df, filings_df = _extract_raw_facts_for_company(comp)
        all_raw_facts.append(facts_df)
        if not filings_df.empty:
            all_filings.append(filings_df)

        # Build quarterly frame keyed by end_date using revenue & total_assets as anchor dates
        item_q_frames: dict[str, pd.DataFrame] = {}
        item_a_frames: dict[str, pd.DataFrame] = {}

        for spec in CANONICAL_XBRL_SPECS:
            sub = facts_df[facts_df["canonical_item"] == spec.canonical_name]
            if spec.fact_nature == "duration":
                item_q_frames[spec.canonical_name] = _resolve_duration_quarterly(sub, spec)
            else:
                item_q_frames[spec.canonical_name] = _resolve_instant_quarterly(sub)
            item_a_frames[spec.canonical_name] = _resolve_annual(sub, spec)

        # Anchor period end dates from core income statement & balance sheet items
        anchor_dates: set[str] = set()
        for anchor_key in ("revenue", "net_income", "total_assets", "operating_cash_flow"):
            df_anc = item_q_frames.get(anchor_key)
            if df_anc is not None and not df_anc.empty:
                anchor_dates.update(df_anc["end_date"].tolist())

        # Keep only dates >= min_year - 1 and align by calendar quarter
        q_rows_by_cq: dict[str, dict[str, Any]] = {}
        for end_d in sorted(anchor_dates):
            cal_yr, cal_q = _to_calendar_quarter(end_d)
            if cal_yr < min_year:
                continue
            # Check how many core items appear on this exact end_date
            core_hits = 0
            for k in ("revenue", "net_income", "total_assets", "stockholders_equity", "operating_cash_flow"):
                dfk = item_q_frames[k]
                if not dfk.empty and (dfk["end_date"] == end_d).any():
                    core_hits += 1
            if core_hits < 2:
                # Skip stray comparative dates without real statement coverage
                continue

            row_dict: dict[str, Any] = {
                "ticker": comp.ticker,
                "cik": comp.cik,
                "company_name": comp.name,
                "sector": comp.sector,
                "industry": comp.industry,
                "period_end_date": end_d,
                "calendar_year": cal_yr,
                "calendar_quarter": cal_q,
                "currency": comp.currency,
            }
            tag_prov: dict[str, str] = {}
            period_types: list[str] = []
            filed_dates: list[str] = []
            forms_used: list[str] = []

            for spec in CANONICAL_XBRL_SPECS:
                df_spec = item_q_frames[spec.canonical_name]
                match = df_spec[df_spec["end_date"] == end_d] if not df_spec.empty else pd.DataFrame()
                if not match.empty:
                    rec = match.iloc[0]
                    row_dict[spec.canonical_name] = float(rec["val"])
                    tag_prov[spec.canonical_name] = f"{rec['tag']} ({rec['period_type']})"
                    period_types.append(str(rec["period_type"]))
                    filed_dates.append(str(rec["filed"]))
                    forms_used.append(str(rec["form"]))
                else:
                    row_dict[spec.canonical_name] = np.nan

            # Derive gross_profit if missing but revenue & cost_of_revenue exist
            if pd.isna(row_dict.get("gross_profit")) and pd.notna(row_dict.get("revenue")) and pd.notna(row_dict.get("cost_of_revenue")):
                row_dict["gross_profit"] = row_dict["revenue"] - row_dict["cost_of_revenue"]
                tag_prov["gross_profit"] = "derived(revenue - cost_of_revenue)"
            # Derive cost_of_revenue if missing but revenue & gross_profit exist
            if pd.isna(row_dict.get("cost_of_revenue")) and pd.notna(row_dict.get("revenue")) and pd.notna(row_dict.get("gross_profit")):
                row_dict["cost_of_revenue"] = row_dict["revenue"] - row_dict["gross_profit"]
                tag_prov["cost_of_revenue"] = "derived(revenue - gross_profit)"
            # Derive total_liabilities if missing but total_assets & stockholders_equity exist
            if pd.isna(row_dict.get("total_liabilities")) and pd.notna(row_dict.get("total_assets")) and pd.notna(row_dict.get("stockholders_equity")):
                row_dict["total_liabilities"] = row_dict["total_assets"] - row_dict["stockholders_equity"]
                tag_prov["total_liabilities"] = "derived(total_assets - stockholders_equity)"

            row_dict["period_type"] = "derived_q4" if "derived_q4" in period_types else "reported_q"
            row_dict["filed_date"] = max(filed_dates) if filed_dates else None
            row_dict["source_form"] = "10-K" if "10-K" in forms_used else (forms_used[0] if forms_used else None)
            row_dict["tag_provenance_json"] = json.dumps(tag_prov)
            core_cols = [
                "revenue",
                "operating_income",
                "net_income",
                "total_assets",
                "stockholders_equity",
                "operating_cash_flow",
            ]
            row_dict["missing_core_count"] = int(sum(pd.isna(row_dict[c]) for c in core_cols))

            # If multiple end_dates map to the same calendar_quarter, keep the one with fewest missing core items
            if cal_q not in q_rows_by_cq or row_dict["missing_core_count"] < q_rows_by_cq[cal_q]["missing_core_count"]:
                q_rows_by_cq[cal_q] = row_dict

        if q_rows_by_cq:
            comp_q_df = pd.DataFrame(list(q_rows_by_cq.values())).sort_values("calendar_quarter")
            quarterly_panels.append(comp_q_df)

        # Annual 10-K records
        ann_dates: set[str] = set()
        for anchor_key in ("revenue", "net_income", "total_assets"):
            df_anc = item_a_frames.get(anchor_key)
            if df_anc is not None and not df_anc.empty:
                ann_dates.update(df_anc["end_date"].tolist())

        ann_rows: list[dict[str, Any]] = []
        for end_d in sorted(ann_dates):
            yr = int(end_d[:4])
            if yr < min_year:
                continue
            row_a: dict[str, Any] = {
                "ticker": comp.ticker,
                "cik": comp.cik,
                "company_name": comp.name,
                "sector": comp.sector,
                "period_end_date": end_d,
                "fiscal_year": yr if int(end_d[5:7]) > 3 else yr - 1,
                "currency": comp.currency,
            }
            hits = 0
            for spec in CANONICAL_XBRL_SPECS:
                df_spec = item_a_frames[spec.canonical_name]
                match = df_spec[df_spec["end_date"] == end_d] if not df_spec.empty else pd.DataFrame()
                if not match.empty:
                    row_a[spec.canonical_name] = float(match.iloc[0]["val"])
                    hits += 1
                else:
                    row_a[spec.canonical_name] = np.nan
            if hits >= 3:
                if pd.isna(row_a.get("gross_profit")) and pd.notna(row_a.get("revenue")) and pd.notna(row_a.get("cost_of_revenue")):
                    row_a["gross_profit"] = row_a["revenue"] - row_a["cost_of_revenue"]
                if pd.isna(row_a.get("total_liabilities")) and pd.notna(row_a.get("total_assets")) and pd.notna(row_a.get("stockholders_equity")):
                    row_a["total_liabilities"] = row_a["total_assets"] - row_a["stockholders_equity"]
                ann_rows.append(row_a)
        if ann_rows:
            annual_panels.append(pd.DataFrame(ann_rows).sort_values("period_end_date"))

    raw_facts_all = pd.concat(all_raw_facts, ignore_index=True) if all_raw_facts else pd.DataFrame()
    filings_all = pd.concat(all_filings, ignore_index=True).drop_duplicates(subset=["ticker", "accession_number"]) if all_filings else pd.DataFrame()
    quarterly_all = pd.concat(quarterly_panels, ignore_index=True) if quarterly_panels else pd.DataFrame()
    annual_all = pd.concat(annual_panels, ignore_index=True) if annual_panels else pd.DataFrame()
    return quarterly_all, annual_all, raw_facts_all, filings_all


def build_macro_tables(
    macro_series: list[MacroSeriesConfig] | None = None,
    raw_fred_dir: Path = RAW_FRED_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse FRED CSVs into monthly/daily clean series and aligned quarterly panel."""
    macro_series = macro_series or get_macro_series()
    long_frames: list[pd.DataFrame] = []
    quarterly_wide: pd.DataFrame | None = None

    for series in macro_series:
        csv_path = raw_fred_dir / f"{series.series_id}.csv"
        if not csv_path.exists():
            continue
        df = pd.read_csv(csv_path, na_values=[".", "", "NA"])
        date_col = df.columns[0]
        val_col = df.columns[1]
        df = df.rename(columns={date_col: "date", val_col: "value"})
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df = df.dropna(subset=["date", "value"]).sort_values("date").reset_index(drop=True)

        # Resample to quarterly end/average
        df_q = df.set_index("date")["value"].resample("QE").mean().to_frame(name="level")
        df_q["yoy_pct"] = df_q["level"].pct_change(4) * 100.0
        df_q["qoq_pct"] = df_q["level"].pct_change(1) * 100.0
        df_q["calendar_quarter"] = [f"{idx.year}Q{idx.quarter}" for idx in df_q.index]
        df_q = df_q.reset_index(drop=True)

        # Long monthly/native record
        df_long = df.copy()
        df_long["date"] = df_long["date"].dt.strftime("%Y-%m-%d")
        df_long["series_id"] = series.series_id
        df_long["series_name"] = series.name
        df_long["category"] = series.category
        long_frames.append(df_long)

        # Wide quarterly columns
        sid = series.series_id.lower()
        q_sub = df_q[["calendar_quarter", "level", "yoy_pct", "qoq_pct"]].rename(
            columns={
                "level": f"{sid}_level",
                "yoy_pct": f"{sid}_yoy_pct",
                "qoq_pct": f"{sid}_qoq_pct",
            }
        )
        if quarterly_wide is None:
            quarterly_wide = q_sub
        else:
            quarterly_wide = quarterly_wide.merge(q_sub, on="calendar_quarter", how="outer")

    macro_long_df = pd.concat(long_frames, ignore_index=True) if long_frames else pd.DataFrame()
    if quarterly_wide is not None:
        quarterly_wide = quarterly_wide.sort_values("calendar_quarter").reset_index(drop=True)
    else:
        quarterly_wide = pd.DataFrame()
    return macro_long_df, quarterly_wide


def build_market_tables(
    companies: list[CompanyConfig] | None = None,
    raw_market_dir: Path = RAW_MARKET_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse yfinance CSVs into daily and quarterly market performance tables."""
    companies = companies or get_companies()
    daily_frames: list[pd.DataFrame] = []
    quarterly_frames: list[pd.DataFrame] = []

    for comp in companies:
        p_path = raw_market_dir / f"{comp.ticker}_prices.csv"
        if not p_path.exists():
            continue
        df = pd.read_csv(p_path)
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        df["daily_ret"] = df["adj_close"].pct_change()
        df["calendar_quarter"] = [f"{d.year}Q{d.quarter}" for d in df["date"]]

        q_agg = (
            df.groupby("calendar_quarter", as_index=False)
            .agg(
                quarter_end_close=("close", "last"),
                quarter_end_adj_close=("adj_close", "last"),
                quarter_avg_close=("close", "mean"),
                quarter_avg_volume=("volume", "mean"),
                quarter_volatility_ann=("daily_ret", lambda x: float(x.std(ddof=1) * np.sqrt(252) * 100.0) if len(x.dropna()) > 5 else np.nan),
                trading_days=("close", "count"),
            )
            .sort_values("calendar_quarter")
        )
        q_agg["ticker"] = comp.ticker
        q_agg["quarter_return_pct"] = q_agg["quarter_end_adj_close"].pct_change() * 100.0
        quarterly_frames.append(q_agg)

        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
        daily_frames.append(df)

    daily_all = pd.concat(daily_frames, ignore_index=True) if daily_frames else pd.DataFrame()
    quarterly_all = pd.concat(quarterly_frames, ignore_index=True) if quarterly_frames else pd.DataFrame()
    return daily_all, quarterly_all


def build_data_quality_audit(
    quarterly_df: pd.DataFrame,
    macro_q_df: pd.DataFrame,
    market_q_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute per-company data coverage, missingness, duplicates, and GAAP identity checks."""
    audit_rows: list[dict[str, Any]] = []
    if quarterly_df.empty:
        return pd.DataFrame()

    core_fields = [
        "revenue",
        "cost_of_revenue",
        "gross_profit",
        "operating_income",
        "net_income",
        "total_assets",
        "total_liabilities",
        "stockholders_equity",
        "operating_cash_flow",
        "capex",
    ]
    for ticker, grp in quarterly_df.groupby("ticker"):
        grp = grp.sort_values("calendar_quarter")
        dup_count = int(grp.duplicated(subset=["ticker", "calendar_quarter"]).sum())
        # Accounting identity check: |Assets - (Liabilities + Equity)| / Assets
        valid_bs = grp.dropna(subset=["total_assets", "total_liabilities", "stockholders_equity"])
        if not valid_bs.empty:
            bs_diff_pct = (
                (valid_bs["total_assets"] - (valid_bs["total_liabilities"] + valid_bs["stockholders_equity"])).abs()
                / valid_bs["total_assets"].replace(0, np.nan)
            ) * 100.0
            max_bs_err = float(bs_diff_pct.max())
            mean_bs_err = float(bs_diff_pct.mean())
        else:
            max_bs_err = np.nan
            mean_bs_err = np.nan

        mkt_count = int((market_q_df["ticker"] == ticker).sum()) if not market_q_df.empty else 0
        missing_summary = {c: int(grp[c].isna().sum()) for c in core_fields if c in grp.columns}
        total_cells = len(grp) * len([c for c in core_fields if c in grp.columns])
        total_missing = sum(missing_summary.values())
        completeness_pct = (1.0 - total_missing / total_cells) * 100.0 if total_cells > 0 else 0.0

        audit_rows.append(
            {
                "ticker": ticker,
                "quarters_count": int(len(grp)),
                "min_quarter": str(grp["calendar_quarter"].min()),
                "max_quarter": str(grp["calendar_quarter"].max()),
                "reported_quarters": int((grp["period_type"] == "reported_q").sum()),
                "derived_q4_quarters": int((grp["period_type"] == "derived_q4").sum()),
                "duplicate_keys": dup_count,
                "core_completeness_pct": round(completeness_pct, 2),
                "max_bs_identity_err_pct": round(max_bs_err, 4) if pd.notna(max_bs_err) else None,
                "mean_bs_identity_err_pct": round(mean_bs_err, 4) if pd.notna(mean_bs_err) else None,
                "market_quarters": mkt_count,
                "macro_quarters_available": int(len(macro_q_df)) if not macro_q_df.empty else 0,
                "missing_by_field_json": json.dumps(missing_summary),
            }
        )
    return pd.DataFrame(audit_rows)


def run_standardization_and_load(
    ingestion_logs: list[dict[str, Any]] | None = None,
    db_path: Path = DB_PATH,
) -> dict[str, int]:
    """Run full standardization, quality audit, and SQLite database build."""
    init_schema(db_path)
    companies = get_companies()
    comp_df = pd.DataFrame(
        [
            {
                "ticker": c.ticker,
                "name": c.name,
                "cik": c.cik,
                "sector": c.sector,
                "industry": c.industry,
                "fiscal_year_end_month": c.fiscal_year_end_month,
                "currency": c.currency,
            }
            for c in companies
        ]
    )
    upsert_dataframe(comp_df, "companies", conflict_cols=["ticker"], db_path=db_path)

    if ingestion_logs:
        log_rows = []
        for entry in ingestion_logs:
            log_rows.append(
                {
                    "entity_key": entry.get("ticker") or entry.get("series_id") or "unknown",
                    "dataset": entry.get("dataset", ""),
                    "status": entry.get("status", ""),
                    "source_url": entry.get("source_url", ""),
                    "retrieved_at": entry.get("retrieved_at", ""),
                    "file_path": entry.get("file_path", ""),
                    "record_count": entry.get("record_count", entry.get("bytes", 0)),
                    "error": entry.get("error"),
                }
            )
        write_dataframe(pd.DataFrame(log_rows), "ingestion_log", db_path=db_path, if_exists="replace")

    quarterly_df, annual_df, raw_facts_df, filings_df = build_standardized_financials(companies)
    macro_long_df, macro_q_df = build_macro_tables()
    market_daily_df, market_q_df = build_market_tables(companies)
    audit_df = build_data_quality_audit(quarterly_df, macro_q_df, market_q_df)

    # Create panel dataset merging quarterly financials, macro, and market data
    panel_df = quarterly_df.copy()
    if not macro_q_df.empty:
        panel_df = panel_df.merge(macro_q_df, on="calendar_quarter", how="left")
    if not market_q_df.empty:
        panel_df = panel_df.merge(market_q_df, on=["ticker", "calendar_quarter"], how="left")

    tables = {
        "standardized_financials": quarterly_df,
        "annual_financials": annual_df,
        "raw_xbrl_facts": raw_facts_df,
        "macro_series_raw": macro_long_df,
        "macro_quarterly": macro_q_df,
        "market_daily": market_daily_df,
        "market_quarterly": market_q_df,
        "panel_dataset": panel_df,
        "data_quality_audit": audit_df,
    }
    counts: dict[str, int] = {}
    if not filings_df.empty:
        upsert_dataframe(
            filings_df,
            "sec_filings",
            conflict_cols=["ticker", "accession_number"],
            db_path=db_path,
        )
    counts["sec_filings"] = int(len(filings_df))
    for name, df in tables.items():
        if not df.empty:
            write_dataframe(df, name, db_path=db_path, if_exists="replace")
        counts[name] = int(len(df))
    return counts
