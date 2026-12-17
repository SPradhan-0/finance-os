# Finance OS: Project Summary

Finance OS is a Python pipeline and Streamlit dashboard for comparing six public companies: P&G, Colgate-Palmolive, Kimberly-Clark, Adobe, Microsoft, and Salesforce. The panel contains 330 firm-quarters from SEC filings, alongside macroeconomic series from FRED and prices from Yahoo Finance. Staples and software are the focus; banks and energy are excluded because their financial statements are not directly comparable to this panel.

## What I built

- SEC Company Facts ingestion with a descriptive User-Agent and request pacing.
- A tag map that preserves missing GAAP lines instead of filling them with estimates.
- A SQLite panel with fiscal periods aligned to calendar quarters for charting.
- Margin, free cash flow, ROIC, and DuPont calculations, with accounting identity checks.
- A Streamlit app with six views: overview, company explorer, financial statements, ratios, revenue forecast, and research note.
- A P&G filing reconciliation that shows revenue, operating income, and operating cash flow beside matching XBRL facts and the SEC filing link.

## What the results can say

The app compares reported financial performance across these six firms and displays exploratory revenue forecasts. Its macro regressions describe associations in a small panel; they do not show that macroeconomic conditions caused company results. Six firms cannot support broad causal claims, and the fiscal-period alignment does not make companies' fiscal years identical.

For methods and the broader set of model results, see [`methodology.md`](methodology.md) and [`research_paper.md`](research_paper.md).
