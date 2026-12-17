# Finance OS Data Acquisition & Quality Audit Report

## 1. Ingestion Summary
All 26 public datasets (6 SEC Company Facts JSONs, 6 SEC Submissions JSONs, 6 `yfinance` market histories, and 8 FRED macroeconomic CSVs) were retrieved cleanly using free public endpoints with zero API keys required.

| entity_key | dataset | status | source_url | retrieved_at | record_count | error |
| --- | --- | --- | --- | --- | --- | --- |
| PG | sec_companyfacts | cached | https://data.sec.gov/api/xbrl/companyfacts/CIK0000080424.json | 2026-12-04T05:32:15.085314+00:00 | 4380776 | N/A |
| PG | sec_submissions | cached | https://data.sec.gov/submissions/CIK0000080424.json | 2026-12-04T05:32:15.154930+00:00 | 176440 | N/A |
| PG | yfinance_market | cached | yfinance://ticker/PG?start=2013-01-01 | 2026-12-04T05:32:15.163281+00:00 | 3502 | N/A |
| CL | sec_companyfacts | cached | https://data.sec.gov/api/xbrl/companyfacts/CIK0000021665.json | 2026-12-04T05:32:15.171720+00:00 | 4015546 | N/A |
| CL | sec_submissions | cached | https://data.sec.gov/submissions/CIK0000021665.json | 2026-12-04T05:32:15.221042+00:00 | 164064 | N/A |
| CL | yfinance_market | cached | yfinance://ticker/CL?start=2013-01-01 | 2026-12-04T05:32:15.228458+00:00 | 3502 | N/A |
| KMB | sec_companyfacts | cached | https://data.sec.gov/api/xbrl/companyfacts/CIK0000055785.json | 2026-12-04T05:32:15.233080+00:00 | 4010505 | N/A |
| KMB | sec_submissions | cached | https://data.sec.gov/submissions/CIK0000055785.json | 2026-12-04T05:32:15.273329+00:00 | 163717 | N/A |
| KMB | yfinance_market | cached | yfinance://ticker/KMB?start=2013-01-01 | 2026-12-04T05:32:15.280330+00:00 | 3502 | N/A |
| ADBE | sec_companyfacts | cached | https://data.sec.gov/api/xbrl/companyfacts/CIK0000796343.json | 2026-12-04T05:32:15.284549+00:00 | 4805613 | N/A |
| ADBE | sec_submissions | cached | https://data.sec.gov/submissions/CIK0000796343.json | 2026-12-04T05:32:15.329130+00:00 | 177982 | N/A |
| ADBE | yfinance_market | cached | yfinance://ticker/ADBE?start=2013-01-01 | 2026-12-04T05:32:15.335560+00:00 | 3502 | N/A |
| MSFT | sec_companyfacts | cached | https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json | 2026-12-04T05:32:15.338584+00:00 | 5472275 | N/A |
| MSFT | sec_submissions | cached | https://data.sec.gov/submissions/CIK0000789019.json | 2026-12-04T05:32:15.385945+00:00 | 201851 | N/A |
| MSFT | yfinance_market | cached | yfinance://ticker/MSFT?start=2013-01-01 | 2026-12-04T05:32:15.394073+00:00 | 3502 | N/A |
| CRM | sec_companyfacts | cached | https://data.sec.gov/api/xbrl/companyfacts/CIK0001108524.json | 2026-12-04T05:32:15.397466+00:00 | 5315712 | N/A |
| CRM | sec_submissions | cached | https://data.sec.gov/submissions/CIK0001108524.json | 2026-12-04T05:32:15.449194+00:00 | 172505 | N/A |
| CRM | yfinance_market | cached | yfinance://ticker/CRM?start=2013-01-01 | 2026-12-04T05:32:15.456412+00:00 | 3502 | N/A |
| CPIAUCSL | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL | 2026-12-04T05:32:15.460814+00:00 | 958 | N/A |
| PPIACO | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=PPIACO | 2026-12-04T05:32:15.461831+00:00 | 1366 | N/A |
| FEDFUNDS | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS | 2026-12-04T05:32:15.462779+00:00 | 869 | N/A |
| GDPC1 | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPC1 | 2026-12-04T05:32:15.463625+00:00 | 319 | N/A |
| PCE | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=PCE | 2026-12-04T05:32:15.464315+00:00 | 814 | N/A |
| UNRATE | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE | 2026-12-04T05:32:15.464972+00:00 | 946 | N/A |
| DGS10 | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10 | 2026-12-04T05:32:15.465726+00:00 | 16937 | N/A |
| DTWEXBGS | fred_macro | cached | https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTWEXBGS | 2026-12-04T05:32:15.467925+00:00 | 5455 | N/A |


## 2. Coverage & Completeness Audit
| ticker | quarters_count | min_quarter | max_quarter | reported_quarters | derived_q4_quarters | duplicate_keys | core_completeness_pct | max_bs_identity_err_pct | mean_bs_identity_err_pct | market_quarters | macro_quarters_available | missing_by_field_json |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ADBE | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 0 | 100.00 | 0.0060 | 0.0002 | 56 | 456 | {"revenue": 0, "cost_of_revenue": 0, "gross_profit": 0, "operating_income": 0, "net_income": 0, "total_assets": 0, "total_liabilities": 0, "stockholders_equity": 0, "operating_cash_flow": 0, "capex": 0} |
| CL | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 0 | 100.00 | 3.3143 | 2.2845 | 56 | 456 | {"revenue": 0, "cost_of_revenue": 0, "gross_profit": 0, "operating_income": 0, "net_income": 0, "total_assets": 0, "total_liabilities": 0, "stockholders_equity": 0, "operating_cash_flow": 0, "capex": 0} |
| CRM | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 0 | 100.00 | 4.6989 | 0.2783 | 56 | 456 | {"revenue": 0, "cost_of_revenue": 0, "gross_profit": 0, "operating_income": 0, "net_income": 0, "total_assets": 0, "total_liabilities": 0, "stockholders_equity": 0, "operating_cash_flow": 0, "capex": 0} |
| KMB | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 0 | 100.00 | 0.0000 | 0.0000 | 56 | 456 | {"revenue": 0, "cost_of_revenue": 0, "gross_profit": 0, "operating_income": 0, "net_income": 0, "total_assets": 0, "total_liabilities": 0, "stockholders_equity": 0, "operating_cash_flow": 0, "capex": 0} |
| MSFT | 55 | 2013Q1 | 2026Q3 | 41 | 14 | 0 | 100.00 | 6.1160 | 0.4243 | 56 | 456 | {"revenue": 0, "cost_of_revenue": 0, "gross_profit": 0, "operating_income": 0, "net_income": 0, "total_assets": 0, "total_liabilities": 0, "stockholders_equity": 0, "operating_cash_flow": 0, "capex": 0} |
| PG | 55 | 2013Q1 | 2026Q3 | 41 | 14 | 0 | 100.00 | 0.5649 | 0.0103 | 56 | 456 | {"revenue": 0, "cost_of_revenue": 0, "gross_profit": 0, "operating_income": 0, "net_income": 0, "total_assets": 0, "total_liabilities": 0, "stockholders_equity": 0, "operating_cash_flow": 0, "capex": 0} |

