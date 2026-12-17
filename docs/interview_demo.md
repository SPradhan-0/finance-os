# TickerBell interview demo (five minutes)

## Walkthrough

1. **0:00–0:40 — Frame the tool.** “TickerBell is a financial statement analysis and SEC disclosure review project. It combines an existing six-company historical panel with separate, source-linked filing review tools. It is an educational project, not an audit or SOX system.”
2. **0:40–1:25 — Show the data trail.** Open Financial Statements or Data Quality. Explain that standardized values retain links to raw XBRL facts and original filings; point out how missing inputs remain missing instead of passing a check.
3. **1:25–2:10 — Show MD&A Analysis.** Select a company, topic, and filing. Walk through reported/prior values, significant-change flag, extracted management passage, and SEC link. Explain that keyword extraction surfaces evidence for a reviewer; it does not infer unsupported causes.
4. **2:10–2:50 — Show Footnote Disclosures / checklist.** Choose a disclosure category and inspect the extracted source passage. Show a checklist evidence reference and reviewer progress. Clarify that text changes are prompts for review, not automatic policy-change conclusions.
5. **2:50–4:25 — Show Robinhood Case Study.** Open the dedicated page. Identify the FY2025 10-K/A and Q3 2026 10-Q by accession. Compare revenue mix, expense categories, stock compensation, net income, and management's filed discussion. Open an actual footnote and note the parser preserves the source text.
6. **4:25–5:00 — Explain tie-outs and limits.** Show the balance sheet equation and nine-month cash bridge. State the calculations, input period, source filing, tolerance, and status. If asked about the 330 DuPont rows, explain that 294 are evaluable and pass, while 36 are insufficient data. End with what needs human review and the verified data scale.

## Three concrete examples

1. **Revenue composition:** In Q3 2026, transaction-based revenue was $867m, net interest revenue $415m, and other revenue $142m, reconciling to $1,424m net revenue. The page extracts the four-period table from the Q3 2026 10-Q and puts management's MD&A nearby.
2. **Expense and earnings movement:** Q3 2026 operating expenses were $739m versus $639m in Q3 2025; net income attributable to Robinhood was $468m versus $556m. The statement labels total revenue as net revenues and does not show an operating income subtotal, so the demo does not manufacture one.
3. **Financial statement checks:** At September 30, 2026, assets of $58,271m equal liabilities of $48,193m plus equity of $10,078m. The nine-month cash movement is $4,861m: CFO $3,983m + CFI $(1,533)m + CFF $2,439m + FX $(28)m. The ending cash measure includes restricted and segregated amounts and is not all unrestricted corporate liquidity.

## SEC/XBRL pipeline

The core pipeline reads SEC submissions and Company Facts, maps reported concepts to canonical financial line items, applies unit and period handling, and writes source-backed results into SQLite. Filing documents are fetched separately, cached, converted from HTML/iXBRL into readable text, and parsed for MD&A and footnotes. The Robinhood case study pins each value to an accession number from its manifest and uses the filing's own HTML table for disaggregated Q3 statement detail. This keeps the case isolated from the six-company warehouse and prevents a later filing from silently replacing the reviewed source.

## Validation framework

Checks compare independently calculated expected and actual values, retain the calculation, variance, tolerance, status, and source context, and should return **INSUFFICIENT DATA** when required inputs are unavailable. The Robinhood demo includes a balance sheet equation and a nine-month cash flow movement bridge. Existing controls include source tie-outs and review exceptions. Passing analytical checks are evidence for a reviewer, not formal control certification.

## Accounting topics demonstrated

- SEC filing forms, accessions, reporting periods, and amendment provenance.
- XBRL concept mapping, duration versus instant facts, and unit scaling.
- Revenue disaggregation, expense classification, and year-over-year analysis.
- Stock-based compensation, credit-loss provisions, liquidity, and cash-flow presentation.
- Footnote/MD&A source tracing, disclosure comparison, balance-sheet and cash-flow reconciliation, and reviewer documentation.
