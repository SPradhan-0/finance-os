"""One-page study note built only from tables already in the database."""

from __future__ import annotations

import pandas as pd

MONTHS = {
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
    7: "July",
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
}


def _money_b(value: float) -> str:
    return f"${value / 1e9:.2f} billion"


def _pct(value: float) -> str:
    return f"{value:.1f}%"


def compose_study_note(
    ratios: pd.DataFrame,
    companies: pd.DataFrame,
    coefs: pd.DataFrame,
    vif: pd.DataFrame,
) -> str:
    """Write the note a reader can finish in a few minutes."""
    ttm = (
        ratios.sort_values("calendar_quarter")
        .groupby("ticker", as_index=False)
        .tail(4)
        .groupby(["ticker", "company_name", "sector"], as_index=False)
        .agg(op_margin=("operating_margin_pct", "mean"), roic=("roic_pct", "last"), revenue=("revenue", "sum"))
    )
    latest_q = str(ratios["calendar_quarter"].max())
    n_obs = int(len(ratios))
    n_firms = int(ratios["ticker"].nunique())

    def line(ticker: str) -> pd.Series:
        return ttm[ttm["ticker"] == ticker].iloc[0]

    pg, cl, kmb = line("PG"), line("CL"), line("KMB")
    adbe, msft, crm = line("ADBE"), line("MSFT"), line("CRM")

    calendars = []
    for row in companies.sort_values("ticker").itertuples(index=False):
        month = MONTHS.get(int(row.fiscal_year_end_month), str(row.fiscal_year_end_month))
        calendars.append(f"{row.ticker} in {month}")

    h1 = coefs[
        (coefs["specification"] == "H1: Inflation & Profit Margins")
        & (coefs["estimator"].str.startswith("Entity Fixed"))
        & (coefs["variable"] == "cpiaucsl_yoy_pct")
    ]
    h1_tech = coefs[
        (coefs["specification"] == "H1: Inflation & Profit Margins")
        & (coefs["estimator"].str.startswith("Entity Fixed"))
        & (coefs["variable"] == "tech_x_cpiaucsl_yoy_pct")
    ]
    vif_top = vif.sort_values("vif", ascending=False).head(2) if not vif.empty else vif

    if h1.empty:
        inflation_sentence = "The inflation regression is not in the database yet."
    else:
        r = h1.iloc[0]
        within = float(r["r2_within"]) if pd.notna(r["r2_within"]) else float("nan")
        inflation_sentence = (
            f"In an entity fixed-effects regression of operating margin on CPI inflation and a short list of controls "
            f"({int(r['n_obs'])} firm-quarters, {int(r['n_entities'])} firms), the CPI year-over-year coefficient is "
            f"{float(r['coef']):.2f} (p = {float(r['p_value']):.3f}). Within R-squared is {within:.2f}. "
            f"That is about {abs(float(r['coef'])):.1f} percentage points of margin per one point of CPI inflation, "
            f"inside the same firm over time."
        )
    if h1_tech.empty:
        interaction_sentence = ""
    else:
        t = h1_tech.iloc[0]
        interaction_sentence = (
            f" The technology interaction on that same inflation term is {float(t['coef']):.2f} "
            f"(p = {float(t['p_value']):.2f}), so this sample does not show a clean staples-versus-software split."
        )

    if len(vif_top) >= 2:
        a, b = vif_top.iloc[0], vif_top.iloc[1]
        vif_sentence = (
            f"Consumer spending (`{a['variable']}`) and a companion macro series (`{b['variable']}`) "
            f"have variance-inflation factors of {float(a['vif']):.0f} and {float(b['vif']):.0f} in `{a['specification']}`. "
            f"Those series move together, so a joint regression cannot hand each one its own story."
        )
    else:
        vif_sentence = "The macro series move together, which is why the joint regressions are hard to read coefficient by coefficient."

    return f"""### The question
How different do household-products companies and software companies look on profitability and cash, and do inflation, spending, and rates line up with those differences?

### Why these six
Procter & Gamble, Colgate-Palmolive, and Kimberly-Clark sell branded staples. Adobe, Microsoft, and Salesforce sell software. I left banks and energy companies out on purpose: their statements do not share these line items, so a pooled margin would be a category error.

### What is in the panel
{n_obs} firm-quarters, {n_firms} companies, through {latest_q}. Filings come from SEC Company Facts, the macro series from FRED, and prices from Yahoo Finance. A missing GAAP tag stays missing.

Fiscal year-ends are {', '.join(calendars)}. Each period end is placed on a calendar quarter with a 45-day midpoint, so June, November, and January year-ends can share one chart. That is alignment. It does not make their fiscal years the same year.

### What the statements show
Trailing twelve months through {latest_q}, average operating margin is {_pct(msft['op_margin'])} at Microsoft and {_pct(adbe['op_margin'])} at Adobe, against {_pct(pg['op_margin'])} at P&G, {_pct(cl['op_margin'])} at Colgate, and {_pct(kmb['op_margin'])} at Kimberly-Clark. Salesforce reported {_money_b(crm['revenue'])} of revenue and a ROIC of {_pct(crm['roic'])}. Adobe's ROIC is {_pct(adbe['roic'])}. I would rather talk about that gap — stock-based pay, goodwill, and what each firm reinvests — than add another model.

### What the regressions can support
{inflation_sentence}{interaction_sentence}

{vif_sentence}

This does not show that inflation causes margins to fall. Six firms is a small cross-section. The honest claim is a conditional association, with the diagnostics left visible on this page.

### What the valuation strip is
The overview multiplies the latest close by shares, adds net debt, and divides by trailing EBITDA. Where the outstanding-share tag is missing, the strip says it used diluted weighted-average shares. It is a screen. It is not a price target, and it is not guidance from the companies.

Budgets stored in the database are assumptions I wrote after the fact. They are labeled simulated and they are not on the front page.
"""
