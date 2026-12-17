# What the project metrics mean

These definitions are tied to the checked-in database and current code. They are deliberately narrower than marketing-style summaries.

## Ten-field completeness: 100%

`data_quality_audit.core_completeness_pct` checks whether ten selected columns are non-null in the 330 standardized firm-quarter rows: revenue, cost of revenue, gross profit, operating income, net income, assets, liabilities, equity, operating cash flow, and capex. That is 3,300 populated cells in this snapshot. It does **not** mean every XBRL fact is present or every value has been independently audited. Gross profit is derived as revenue less cost of revenue when needed, and some Q4 values are derived from annual minus year-to-date filing values. Optional fields are outside this 10-field denominator.

## $0.00 tie-out variance

The reconciliation in `src/analytics/screens.py` selects the latest `reported_q` record for PG, MSFT, and CRM. For each company it compares standardized revenue, operating income, and operating cash flow with the matching raw Company Facts XBRL fact, preferring the same filing date and form and recording the accession, tag, period, and duration. In the current snapshot this is 9 comparisons for 2026Q3, each difference exactly $0.00.

This is a useful check for mapping, period selection, scaling, or transformation drift between raw facts and the standardized output. The raw fact is also the upstream source used by standardization, so this is not independent confirmation against a separately keyed statement or an auditor's tie-out. The filing link and tag should accompany any resume/interview claim.

## DuPont identity checks

The three-step TTM identity is:

`(TTM net income / TTM revenue) × (TTM revenue / average assets) × (average assets / average equity) = TTM net income / average equity`.

The program compares the left-hand decomposition with its calculated ROE, with a tolerance below `0.0001` percentage points. In the current data, 330 rows exist; 294 have evaluable values and all 294 meet tolerance. The other 36 are **INSUFFICIENT DATA** because the TTM/average-balance inputs are not available or usable. A previous flag incorrectly treated missing error values as passes; code now retains missing as null and assigns an explicit `INSUFFICIENT DATA` status. Do not say “330 checks passed.”

## Missing inputs in calculated ratios

The ratio calculation now leaves FCF unavailable unless both operating cash flow and capex are present, and leaves EBITDA unavailable unless operating income and depreciation/amortization are present. Quick ratio and inventory days also remain unavailable when required inventory data is missing. ROIC uses period-level NOPAT (`operating income × (1 − effective tax rate)`) only when tax expense and pre-tax income support an observed rate; the existing effective-tax-rate guardrail clips that rate to 0%–50%. It no longer inserts an assumed 21% rate when inputs are unavailable. Gross-profit and balance-sheet reconciliation flags remain null when source values are insufficient instead of counting those rows as passes.

## “One month to 33 seconds”

The checked-in code and data do not contain a benchmark log or reproducible baseline defining a one-month manual process or a 33-second refresh interval. That statement is not defensible from this repository alone and should be removed from a resume unless you can document both workflows, what was timed, machine/environment, and repeated run results. If timed independently, describe only the measured automated run and label the prior manual duration as an estimate with a clear basis.
