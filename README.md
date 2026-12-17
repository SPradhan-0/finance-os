# Finance OS

Finance OS is a Python and Streamlit project that organizes SEC filing data, FRED macroeconomic series, and Yahoo Finance prices for six public companies. Its SQLite panel contains 330 firm-quarters across consumer staples (PG, CL, KMB) and software (ADBE, MSFT, CRM).

The dashboard includes financial analysis views, a Data Quality & Validation page, SEC reporting and control modules, and a standalone Robinhood case study:

- **SEC Footnote Disclosures**: Deterministic extraction and classification of 10-K and 10-Q footnotes across ten accounting categories, including investments/fair value and credit losses where applicable, with original text and EDGAR links.
- **MD&A Analysis**: Item 7 (10-K) and Item 2 (10-Q) commentary extraction linked to reported GAAP financial metrics and YoY changes.
- **Internal Controls & Tie-Outs**: SOX-inspired analytical control catalog (`CTRL-01`–`CTRL-08`), XBRL and YTD-bridge tie-outs, exception tracking, and explicit human sign-off workflow (not a formal SOX 404 compliance claim).
- **GAAP / SEC Disclosure Checklist**: Configurable checklist separating regulatory references and analytical review suggestions, linking filing evidence, and tracking human review progress separately from automated findings.
- **Peer Disclosure Benchmarking**: Cross-company and multi-period policy, timing, quantitative, and language-shift comparisons across PG, CL, KMB, ADBE, MSFT, and CRM.
- **Robinhood Case Study**: Accession-pinned review of Robinhood's FY2025 amended 10-K and Q3 2026 10-Q, with extracted statements, MD&A, footnotes, and two deterministic tie-outs. The case study is separate from the six-company warehouse.

Control exceptions retain status and investigation-note changes in an append-only history. Reviewer names are user-entered and are not authenticated identities. Controls with insufficient source values are not treated as passes.

## Optional AI Configuration

External AI summarization is **off by default** and never sends data externally unless explicitly configured via environment variables (`TICKERBELL_AI_ENABLED=true`, `TICKERBELL_AI_PROVIDER=anthropic|openai`, and the corresponding `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`). All AI-generated summaries remain separated from extracted SEC facts and require human verification.

The AI feature currently summarizes selected footnote passages with source links; it is not a general chat assistant over all company data.

The financial analysis covers margins, free cash flow, ROIC, and DuPont ratios. Revenue forecasts and the macro regressions are exploratory. The macro results are descriptive associations from a six-company sample, not causal evidence or company guidance. Banks and energy companies are excluded because their statements are not directly comparable to this panel.

## Run locally

```bash
source .venv/bin/activate
streamlit run src/app/main.py
```

The dashboard reads the checked-in SQLite database at `data/processed/finance_os.db`. To rebuild it from source data, run:

```bash
python -m src.run_all
```

The rebuild retrieves filings and market data, so use it when you want to refresh the database. The committed database is sufficient to run the dashboard without repeating ingestion.

Run the automated tests from the project root with `.venv/bin/pytest -q`.

## Share the app

`http://localhost:8501` is reachable only from this Mac. To publish a shareable link, put the project in a GitHub repository and deploy it through [Streamlit Community Cloud](https://share.streamlit.io) with `src/app/main.py` as the app file. Include `src/`, `companies.yaml`, `requirements.txt`, `.streamlit/config.toml`, `data/processed/finance_os.db`, `data/case_study/robinhood/`, and `docs/`. `.gitignore` excludes the virtual environment, raw re-downloadable data, and local secrets.

## Data and scope

- SEC Company Facts supplies reported financial facts. Missing GAAP tags remain missing rather than being filled with estimates.
- Fiscal period ends are aligned to calendar quarters for comparison; this does not make different fiscal years equivalent.
- The relative-value figures are a screen based on available prices, shares, net debt, EBITDA, and free cash flow. They are not price targets.
- Forecast and scenario values are model outputs, not company budgets or guidance.
- MD&A and footnote extraction use deterministic parsing and keyword rules; unusual filing layouts can be missed, so extracted passages need human review.
- Checklist references and applicability support review but do not certify GAAP or SEC compliance. Peer text similarities and differences are screening cues, not evidence of an accounting policy change or noncompliance.
- Finance OS is an educational analysis and disclosure review tool, not a formal SOX control environment, audit opinion, or substitute for professional accounting review.
- The checked-in warehouse currently contains 6 companies, 330 firm-quarter rows (2013Q1–2026Q3), 47,124 raw XBRL facts, and 165 filing records. It has 43 application tables. The 39 canonical concepts declare 83 tag mappings; 79 distinct XBRL tags appear in the stored facts. These counts can change if the warehouse is rebuilt.
- The Robinhood snapshot contains the FY2025 10-K/A (accession `0001783879-26-000029`) and Q3 2026 10-Q (accession `0001783879-26-000167`) and an SEC Company Facts snapshot. Keep the case-study source files with the app deployment for offline access. The displayed tie-outs cover selected equations only.

See [`docs/methodology.md`](docs/methodology.md) for construction details, [`docs/architecture_expansion.md`](docs/architecture_expansion.md) for module architecture and limits, and [`docs/research_paper.md`](docs/research_paper.md) for the longer research write-up.

For a concise codebase baseline and the interview walkthrough, see [`docs/project_audit.md`](docs/project_audit.md) and [`docs/interview_demo.md`](docs/interview_demo.md).
For defensible definitions of project metrics and tie-outs, see [`docs/metric_definitions.md`](docs/metric_definitions.md).
