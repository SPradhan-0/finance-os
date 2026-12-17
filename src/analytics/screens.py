"""Relative-value screen and filing tie-out. Both read stored facts; neither fills gaps."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sec_filing_index_url(cik: str, accession: str) -> str:
    """Build the SEC EDGAR index URL for one accession number."""
    cik_int = str(int(str(cik)))
    flat = accession.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{flat}/{accession}-index.html"


def build_relative_value(
    standardized: pd.DataFrame,
    ratios: pd.DataFrame,
    market_daily: pd.DataFrame,
) -> pd.DataFrame:
    """Latest close times shares, plus net debt, over trailing EBITDA.

    Share count prefers common shares outstanding. If that tag is missing, the
    screen uses diluted weighted-average shares and labels the substitution.
    """
    if standardized.empty or ratios.empty or market_daily.empty:
        return pd.DataFrame()

    prices = market_daily.copy()
    prices["date"] = pd.to_datetime(prices["date"])
    prices = prices.sort_values("date").groupby("ticker", as_index=False).tail(1)
    prices = prices[["ticker", "date", "close"]].rename(columns={"date": "price_date", "close": "last_close"})

    shares = standardized.sort_values("calendar_quarter").groupby("ticker", as_index=False).tail(1)
    share_rows: list[dict] = []
    for row in shares.itertuples(index=False):
        outstanding = getattr(row, "common_shares_outstanding", np.nan)
        diluted = getattr(row, "weighted_avg_shares_diluted", np.nan)
        if pd.notna(outstanding) and float(outstanding) > 0:
            count, basis = float(outstanding), "Common shares outstanding"
        elif pd.notna(diluted) and float(diluted) > 0:
            count, basis = float(diluted), "Diluted weighted-average shares"
        else:
            count, basis = np.nan, "Unavailable"
        share_rows.append({"ticker": row.ticker, "shares": count, "share_basis": basis})
    share_df = pd.DataFrame(share_rows)

    latest = ratios.sort_values("calendar_quarter").groupby("ticker", as_index=False).tail(1)
    ttm = (
        ratios.sort_values("calendar_quarter")
        .groupby("ticker", as_index=False)
        .tail(4)
        .groupby("ticker", as_index=False)
        .agg(ttm_ebitda=("ebitda", "sum"), ttm_fcf=("free_cash_flow", "sum"))
    )
    snap = latest[["ticker", "company_name", "sector", "calendar_quarter", "net_debt"]].merge(ttm, on="ticker", how="left")
    snap = snap.merge(share_df, on="ticker", how="left").merge(prices, on="ticker", how="left")
    snap["market_cap"] = snap["last_close"] * snap["shares"]
    snap["enterprise_value"] = snap["market_cap"] + snap["net_debt"]
    snap["ev_to_ebitda"] = np.where(snap["ttm_ebitda"] > 0, snap["enterprise_value"] / snap["ttm_ebitda"], np.nan)
    snap["fcf_yield_pct"] = np.where(snap["market_cap"] > 0, snap["ttm_fcf"] / snap["market_cap"] * 100.0, np.nan)
    snap = snap.rename(columns={"calendar_quarter": "fundamentals_quarter"})
    return snap.sort_values(["sector", "ticker"]).reset_index(drop=True)


def tie_out_latest_reported_quarter(
    standardized: pd.DataFrame,
    raw_facts: pd.DataFrame,
    ticker: str,
) -> pd.DataFrame:
    """Match revenue, operating income, and operating cash flow to a quarterly XBRL fact.

    The quarter is the latest `reported_q` row (a figure taken from a filing, not a
    derived fourth quarter). The preferred fact lasts about one quarter and shares
    the period-end date. The difference is standardized minus the filed fact.
    """
    items = ["revenue", "operating_income", "operating_cash_flow"]
    company = standardized[standardized["ticker"] == ticker].sort_values("calendar_quarter")
    reported = company[company["period_type"] == "reported_q"] if "period_type" in company.columns else company
    if reported.empty:
        return pd.DataFrame()
    row = reported.iloc[-1]
    end = str(row["period_end_date"])[:10]
    filed_date = str(row.get("filed_date", ""))[:10]
    source_form = str(row.get("source_form", ""))
    cik = str(row["cik"]) if "cik" in reported.columns and pd.notna(row["cik"]) else ""

    facts = raw_facts[
        (raw_facts["ticker"] == ticker)
        & (raw_facts["canonical_item"].isin(items))
        & (raw_facts["end_date"].astype(str).str.slice(0, 10) == end)
        & (raw_facts["form"].isin(["10-Q", "10-K"]))
    ].copy()
    if facts.empty:
        return pd.DataFrame()

    records: list[dict] = []
    for item in items:
        pool = facts[facts["canonical_item"] == item].copy()
        if pool.empty or pd.isna(row[item]):
            continue
        quarterly = pool[pool["duration_days"].between(75, 100)]
        pool = quarterly if not quarterly.empty else pool
        # Match the filing that supplied this standardized row. Choosing the
        # numerically closest fact can hide a mapping error or a later restatement.
        same_filing = pool[
            (pool["filed"].astype(str).str.slice(0, 10) == filed_date)
            & (pool["form"] == source_form)
        ]
        if not same_filing.empty:
            pool = same_filing
        best = pool.sort_values("filed", ascending=False).iloc[0]
        accession = str(best["accn"])
        records.append(
            {
                "ticker": ticker,
                "calendar_quarter": row["calendar_quarter"],
                "period_end_date": end,
                "line_item": item,
                "standardized_usd": float(row[item]),
                "xbrl_usd": float(best["val"]),
                "diff_usd": float(row[item]) - float(best["val"]),
                "xbrl_tag": best["tag"],
                "form": best["form"],
                "fiscal_period": best["fp"],
                "filing_match": "Same filing date and form" if not same_filing.empty else "Closest available filing",
                "duration_days": best["duration_days"],
                "filed": str(best["filed"])[:10],
                "accession": accession,
                "filing_url": sec_filing_index_url(cik, accession) if cik else "",
            }
        )
    return pd.DataFrame(records)
