# Finance OS Technical Methodology

## 1. XBRL Standardization & Fiscal-Calendar Alignment
- **Source APIs:** SEC EDGAR Company Facts JSON and Submissions JSON (`User-Agent: FinanceOS-Research contact@financeos.local`, rate limit `>= 0.20s` per request).
- **Prioritized `us-gaap` Taxonomy:** Each canonical line item (e.g., `revenue`, `cost_of_revenue`, `operating_cash_flow`, `capex`) maps to an ordered tuple of `us-gaap` tags in `src/storage/xbrl_mapping.py`.
- **Duration Extraction & Discontinued-Operations Consistency:** Direct 3-month (`65–115 days`) observations are preferred when reported. For YTD-only lines (common in cash flow statements) and Q4 standalone flows, the standardizer computes `YTD_t - YTD_{t-1}` matching fiscal year `start_date` within +/- 7 days. For `derived_q4` (`FY - YTD_Q3`), original-basis filings (`filed - end_date <= 150 days`) are paired so retrospective discontinued-operations reclassifications in later comparative 10-Ks do not distort historical Q4 values.
- **45-Day Midpoint Alignment:** Fiscal period end dates (e.g., Jan 31 for `CRM`, Jun 30 for `PG`/`MSFT`, late Nov/early Dec for `ADBE`, Dec 31 for `CL`/`KMB`) are mapped via `period_end_date - 45 days` to canonical calendar quarters (`YYYYQ1`–`YYYYQ4`) for clean panel merging.

## 2. Financial Statement Analytics & Validation
- Margins, YoY/QoQ growth, EBITDA (`Operating Income + D&A`), Free Cash Flow (`Operating CF - CapEx`), liquidity ratios, debt multiples (`Net Debt / TTM EBITDA`), TTM ROA, ROE, ROIC (`NOPAT / Avg Invested Capital`), 3-step DuPont decomposition, Cash Conversion Cycle (`DSO + DIO - DPO`), CapEx intensity, and Sloan accruals (`(NI_TTM - OCF_TTM) / Avg Assets`).
- Accounting identities (`Gross Profit = Revenue - COGS`, `Assets = Liabilities + Equity`, `DuPont ROE == ROE`) are explicitly audited in `gaap_reconciliation_checks`.

## 3. FP&A Budgeting & Scenario Separation
- Historical GAAP actuals carry `is_simulated = 0` (`record_type = 'historical_actual'`).
- Driver-based rolling 4Q forecasts (`Base`, `Bull`, `Bear`), simulated prior-year backtest budgets, and 2D sensitivity tables carry `is_simulated = 1` (`is_simulated_budget = 1`) and are strictly segregated from GAAP tables.

## 4. Quantitative Forecasting & Zero Leakage
- Five models (`Historical_Growth_Baseline`, `Ridge_Macro_Regression` with `StandardScaler`, `Holt_Winters_ETS`, `SARIMA`, `Random_Forest_ML`) are evaluated via an expanding-window rolling-origin split over the trailing 8 quarters using strictly lagged (`t-1` or earlier) features.
- Conformal/residual-based 80% and 95% prediction intervals scale by `sqrt(horizon)`.

## 5. Stochastic Risk & Non-Fraud Outlier Detection
- **Monte Carlo:** 2,000 Cholesky-correlated Normal paths per company linking revenue growth and operating margin shocks alongside CapEx intensity variation under Baseline and 3 stress scenarios (`Stagflation Margin Squeeze`, `Demand Recession Shock`, `Rate & CapEx Spike`).
- **Anomaly Detection:** Per-company Z-scores (`|z| >= 2.5`) and multivariate `IsolationForest` (`contamination=0.08`). Flagged rows are labeled strictly `Statistical Outlier (Non-Fraud)`.
