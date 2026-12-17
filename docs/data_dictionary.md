# Finance OS Data Dictionary

## SQLite Database (`data/processed/finance_os.db`)

| Table | Purpose | Primary Keys |
|---|---|---|
| `companies` | Extensible company universe metadata from `companies.yaml` | `ticker` |
| `standardized_financials` | Aligned quarterly GAAP income, balance sheet, and cash flow items | `(ticker, calendar_quarter)` |
| `annual_financials` | Annual 10-K standardized GAAP statements | `(ticker, fiscal_year)` |
| `macro_quarterly` | Quarterly resampled FRED indicators (levels, YoY %, QoQ %) | `calendar_quarter` |
| `market_quarterly` | Quarterly equity price, return, volatility, and volume from `yfinance` | `(ticker, calendar_quarter)` |
| `panel_dataset` | Merged firm-quarter fundamental + macro + market panel | `(ticker, calendar_quarter)` |
| `financial_ratios` | Growth, margins, liquidity, leverage, ROIC, DuPont, accruals, validation flags | `(ticker, calendar_quarter)` |
| `fpa_rolling_forecasts` | Actuals (`is_simulated=0`) & Base/Bull/Bear 4Q projections (`is_simulated=1`) | `(ticker, calendar_quarter, scenario)` |
| `fpa_budget_variances` | Simulated historical budget vs GAAP actual variances | `(ticker, calendar_quarter)` |
| `econometric_coefficients` | Panel estimation coefficients, SEs, t-stats, p-values, R2 | `(specification, estimator, variable)` |
| `forecast_evaluations` | Rolling-origin out-of-sample MAE, RMSE, MAPE, Bias | `(ticker, target_metric, model_name)` |
| `risk_monte_carlo_summary` | 2,000-iteration stochastic percentiles (`p05`–`p95`) | `(ticker, metric)` |
| `statistical_anomalies` | Z-score & Isolation Forest statistical outlier flags (Non-Fraud) | `(ticker, calendar_quarter)` |
| `data_quality_audit` | Per-company coverage, duplicate checks, completeness %, BS identity checks | `ticker` |
| `ingestion_log` | Source URLs, retrieval timestamps, statuses, and record counts | `id` |
| `schema_migrations` | Versioned SQLite migration history | `version` |
| `filing_documents` | Retrieved 10-K / 10-Q HTML document paths, SHA-256 hashes, and SEC URLs | `doc_id` / `(ticker, accession_number)` |
| `disclosure_categories` | Seeded 8 accounting disclosure categories and ASC topic mappings | `category_id` / `category_key` |
| `extracted_disclosures` | Classified SEC footnote disclosures with verbatim text and provenance | `disclosure_id` |
| `mda_sections` | Extracted Item 7 (10-K) and Item 2 (10-Q) MD&A sections | `mda_id` |
| `mda_financial_references` | MD&A topic passages linked to reported GAAP metrics and YoY changes | `ref_id` |
| `peer_disclosure_comparisons` | Cross-company & period-over-period policy, timing, and quantitative summaries | `comparison_id` |
| `control_definitions` | SOX-inspired automated control catalog (`CTRL-01`–`CTRL-08`) | `control_id` |
| `control_executions` | Historical append-only control test execution records and evidence | `execution_id` |
| `reconciliation_results` | Line-by-line XBRL & formula tie-out variances with SEC filing links | `recon_id` |
| `control_exceptions` | Logged control warnings/failures with investigation and resolution tracking | `exception_id` |
| `review_documentation` | Explicit human prepared-by / reviewed-by / approval workflow records | `review_id` |
| `disclosure_checklist_items` | Configurable GAAP & SEC checklist items (Regulatory vs. Analytical) | `item_id` |
| `disclosure_evidence` | Filing-linked checklist review statuses and reviewer comments | `evidence_id` |

## Tracked Universe
| ticker | name | cik | sector | industry | fiscal_year_end_month | currency |
| --- | --- | --- | --- | --- | --- | --- |
| PG | The Procter & Gamble Company | 0000080424 | Consumer Staples | Household & Personal Products | 6 | USD |
| CL | Colgate-Palmolive Company | 0000021665 | Consumer Staples | Household & Personal Products | 12 | USD |
| KMB | Kimberly-Clark Corporation | 0000055785 | Consumer Staples | Household & Personal Products | 12 | USD |
| ADBE | Adobe Inc. | 0000796343 | Technology | Application Software | 11 | USD |
| MSFT | Microsoft Corporation | 0000789019 | Technology | Systems & Enterprise Software | 6 | USD |
| CRM | Salesforce, Inc. | 0001108524 | Technology | Cloud Enterprise Software | 1 | USD |

