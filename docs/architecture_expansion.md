# TickerBell Architecture and Reporting Review Modules

## Current architecture

TickerBell is an existing Python, SQLite, and Streamlit financial analysis project. It is organized into separate ingestion, storage, analytics, disclosure, control, risk, econometrics, reporting, and application modules.

- `src/ingestion/` collects SEC Company Facts, SEC filing documents, FRED series, and Yahoo Finance prices. Filing HTML is cached locally and registered with filing metadata, URLs, retrieval status, byte counts, and a SHA-256 digest.
- `src/storage/` standardizes financial facts, aligns fiscal periods for panel comparison, and manages SQLite schema migrations. Standardized company and filing records use upserts so reruns preserve dependent disclosure and control data.
- `src/analytics/` calculates statements, ratios, margins, ROIC, DuPont relationships, forecasts, and tie-out helpers.
- `src/analytics/performance.py` calculates same-fiscal-quarter, fiscal-YTD, and annual historical actual variances with explicit incomplete-period handling. `src/analytics/retail_scenario.py` keeps the fictional retailer assumptions and calculation logic separate from Streamlit.
- `src/disclosures/` extracts MD&A and footnote text, classifies footnotes deterministically, compares language across peers and periods, and contains the opt-in AI summary adapter.
- `src/controls/` runs reproducible analytical controls, stores execution and reconciliation records, manages exceptions, and provides disclosure checklist evidence and reviewer workflows.
- `src/app/` contains the Streamlit navigation and page views. The reporting pages include footnotes, MD&A, controls/tie-outs and exception tracking, checklist review, peer disclosure comparison, and data quality/validation. Other financial analysis pages remain part of the app.
- `src/app/views/p23_financial_performance.py` provides company/peer financial trends, calculated metrics, historical comparisons, and quarterly mapped-tag source traces. `p24_retail_finance.py` is a clearly labeled fictional retail scenario page.
- `src/app/views/p25_app_guide.py` provides a deterministic, no-AI visitor guide with in-app links and plain-language explanations. `TICKERBELL_READ_ONLY=true` disables reviewer and control writes for public demo hosting.
- `src/run_all.py` coordinates ingestion, standardization, analytics, SEC disclosure extraction, peer comparisons, controls, and checklist evidence generation.

## Data flow

```text
SEC Company Facts + filing HTML + market/macro sources
        ↓
cached source files and filing provenance in SQLite
        ↓
standardized financial panel and calculated metrics
        ↓
footnote / MD&A extraction, peer comparisons, tie-outs, checklist evidence
        ↓
Streamlit review pages with links back to source filings
```

Extracted filing text remains separate from calculated metrics and any optional AI summaries. Source URLs and accession numbers are stored with filing-derived records. Historical executions are appended so a new control run does not replace prior results.

## Database changes

`src/storage/migrations.py` applies versioned SQLite migrations. The reporting modules use normalized tables for filing documents, disclosure categories, extracted footnotes, MD&A sections and metric references, control definitions and executions, reconciliation results, exceptions, reviewer documentation, checklist items and evidence, and peer disclosure comparisons.

Migration 004 adds `control_exception_history`, an append-only record of status and investigation-note changes. Migration 006 adds a separate `review_progress` field to checklist evidence, so automated evidence findings remain distinct from human work status. Existing project metrics and raw filing data are not rewritten by these migrations. The app calls `init_schema()` at startup to apply pending migrations.

The core pipeline still writes a number of analytical tables from pandas. Those generated tables are outputs and may be replaced on recalculation; normalized SEC review records are maintained separately with keys and foreign-key relationships.

## Review modules and limits

- **MD&A:** deterministic Item 7 (10-K) and Item 2 (10-Q) extraction, topic tagging, passage selection, financial metric references, and period comparison. A keyword-matched passage is evidence to inspect, not proof of management causation.
- **Footnotes:** deterministic note parsing and classification across ten topics, including investments/fair value and credit losses where present, with filing links, original text, category filters, and search. Some topics do not apply to every company. Extraction depends on locally available filing documents and can miss unusual layouts.
- **Controls and tie-outs:** eight SOX-inspired analytical controls, SEC XBRL reconciliations, execution history, exception status and notes, reviewer sign-off, and change history. Missing source values are recorded as not run or incomplete rather than treated as a successful check. This is not a formal SOX 404 control environment or audit opinion.
- **Checklist:** configurable review items with filing evidence and explicit reviewer status. Regulatory references and applicability require professional review; checklist completion does not certify GAAP or SEC compliance.
- **Peer comparison:** text similarity, extracted phrases, timing/term clues, and quantitative mentions. Wording differences do not establish accounting-policy differences or noncompliance.
- **AI:** off by default. When explicitly configured, summaries use a selected source passage, retain the source reference, and remain unverified pending human review. There is no general-purpose chat over all project data.

The data universe is six nonfinancial public companies (PG, CL, KMB, ADBE, MSFT, CRM). Fiscal periods are aligned to calendar quarters for comparison, which does not make fiscal years equivalent. Forecasts and macro analysis are exploratory.

## Verification

Run the automated suite from the project root:

```bash
.venv/bin/pytest -q
```

The tests cover data ingestion and schema integrity, calculations, MD&A and footnote extraction, peer comparisons, control and checklist workflows, AI opt-in behavior, reporting outputs, and Streamlit page rendering. Tests do not replace professional review of accounting requirements or source filings.
