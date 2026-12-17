# Macroeconomic Conditions and Corporate Financial Performance Across Industries: Empirical Panel Evidence from Technology and Consumer Staples (2013–2026)

**Platform:** Finance OS v1.0 | **Sample:** 6 Public Firms, 330 Firm-Quarter Observations (`2013Q1`–`2026Q3`)  
**Note on Causal Inference:** All estimates represent observational conditional associations derived from panel regressions with entity-clustered or robust standard errors and do not establish structural causal claims.

---

## Abstract

This paper investigates how macroeconomic fluctuations—specifically consumer and producer inflation, monetary policy rates, consumer spending, real GDP growth, and foreign exchange movements—associate with corporate profitability, top-line growth, and capital investment across two structurally distinct equity sectors: **Consumer Staples** (`PG`, `CL`, `KMB`) and **Technology** (`ADBE`, `MSFT`, `CRM`). Using a balanced panel of 330 firm-quarter GAAP observations constructed directly from SEC EDGAR XBRL filings (`10-K` and `10-Q`) merged with 8 FRED macroeconomic series, we estimate Pooled OLS, Entity Fixed Effects, Random Effects, and Two-Way Fixed Effects models with sector interaction terms. Formal Hausman specification tests, Variance Inflation Factors (VIF), Breusch-Pagan/White heteroskedasticity tests, Durbin-Watson/Wooldridge autocorrelation tests, and ADF/KPSS stationarity diagnostics are reported in full.

---

## 1. Research Questions & Literature Context

We empirically examine the central question: **"How do macroeconomic conditions influence corporate financial performance across industries?"** decomposed into five testable hypotheses:

1. **H1 (Inflation & Profit Margins):** How do CPI (`CPIAUCSL`) and PPI (`PPIACO`) inflation associate with corporate operating margins, and does pricing power differ between Consumer Staples and asset-light Technology firms?
2. **H2 (Consumer Spending & Revenue Growth):** How strongly does aggregate Personal Consumption Expenditures (`PCE`) and Real GDP (`GDPC1`) growth translate into quarterly YoY corporate revenue growth?
3. **H3 (Interest Rates & Capital Investment):** Do higher policy rates (`FEDFUNDS`) and 10-year Treasury yields (`DGS10`) associate with changes in corporate CapEx intensity (`CapEx / Revenue`)?
4. **H4 (Exchange Rates & Corporate Revenue):** Does U.S. Dollar appreciation (`DTWEXBGS` YoY %) associate with top-line headwinds for multinational staples and enterprise software issuers?
5. **H5 (Cross-Industry Heterogeneity):** Controlling for firm fixed effects and common macro time shocks via Two-Way Fixed Effects, do Technology firms exhibit statistically distinct sensitivity to inflation and interest rates relative to Consumer Staples?

Prior corporate finance literature emphasizes cash-flow duration, operating leverage, and pass-through pricing power as mechanisms driving cross-industry heterogeneity in macro sensitivity (e.g., Boudoukh et al., 1994 on inflation pass-through; Bernanke & Gertler, 1995 on the credit/interest-rate channel; Gomes et al., 2003 on investment dynamics).

---

## 2. Data Sources & Panel Construction

Corporate financial fundamentals are extracted from SEC EDGAR Company Facts (`https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json`) and Submissions APIs using a prioritized `us-gaap` XBRL tag taxonomy. Standalone Q4 duration items are computed via fiscal-year-to-date differencing on consistent filing-basis snapshots, and fiscal period ends are aligned to calendar quarters via a 45-day midpoint mapping rule. Macroeconomic indicators are sourced from public FRED CSV endpoints (`CPIAUCSL`, `PPIACO`, `FEDFUNDS`, `GDPC1`, `PCE`, `UNRATE`, `DGS10`, `DTWEXBGS`).

### Universe & Coverage Audit
| ticker | quarters_count | min_quarter | max_quarter | reported_quarters | derived_q4_quarters | core_completeness_pct |
| --- | --- | --- | --- | --- | --- | --- |
| ADBE | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 100.00 |
| CL | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 100.00 |
| CRM | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 100.00 |
| KMB | 55 | 2013Q1 | 2026Q3 | 42 | 13 | 100.00 |
| MSFT | 55 | 2013Q1 | 2026Q3 | 41 | 14 | 100.00 |
| PG | 55 | 2013Q1 | 2026Q3 | 41 | 14 | 100.00 |


---

## 3. Econometric Methodology

For firm $i \in \{1,\dots,6\}$ and calendar quarter $t$, we estimate:

$$Y_{it} = \alpha_i + \gamma_t + \beta' X_{t} + \delta' (\text{Tech}_i \times X_t) + \phi \ln(\text{Assets}_{it}) + \varepsilon_{it}$$

where $\text{Tech}_i \in \{0,1\}$ indicates Technology sector membership (`ADBE`, `MSFT`, `CRM`), $\alpha_i$ captures time-invariant firm heterogeneity, and $\gamma_t$ captures common macro time shocks in Two-Way Fixed Effects (which absorbs pure $X_t$ terms while identifying $\delta$, the differential sector sensitivity). Dependent ratios are winsorized at the 1st/99th percentiles to prevent single-quarter M&A or tax-reform outliers from distorting linear slopes. Standard errors are clustered by firm (`cluster_entity=True`) in Pooled OLS, Entity FE, and Two-Way FE, and heteroskedasticity-robust in Random Effects.

---

## 4. Empirical Results

### 4.1 Entity Fixed Effects Estimates (Clustered Standard Errors)
| specification | variable | coef | std_err | t_stat | p_value | r2_within | n_obs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H1: Inflation & Profit Margins | cpiaucsl_yoy_pct | -1.2307 | 0.4787 | -2.5707 | 0.0106 | 0.3678 | 330 |
| H1: Inflation & Profit Margins | ppiaco_yoy_pct | 0.2635 | 0.0725 | 3.6333 | 0.0003 | 0.3678 | 330 |
| H1: Inflation & Profit Margins | fedfunds_level | 1.2434 | 0.6307 | 1.9716 | 0.0495 | 0.3678 | 330 |
| H1: Inflation & Profit Margins | unrate_level | 0.2258 | 0.3555 | 0.6352 | 0.5257 | 0.3678 | 330 |
| H1: Inflation & Profit Margins | tech_x_cpiaucsl_yoy_pct | 0.8512 | 0.6445 | 1.3207 | 0.1876 | 0.3678 | 330 |
| H1: Inflation & Profit Margins | log_assets | 6.5483 | 1.7173 | 3.8132 | 0.0002 | 0.3678 | 330 |
| H2: Consumer Spending & Revenue Growth | pce_yoy_pct | -0.4164 | 0.7171 | -0.5807 | 0.5619 | 0.0855 | 306 |
| H2: Consumer Spending & Revenue Growth | gdpc1_yoy_pct | 0.7009 | 1.0424 | 0.6724 | 0.5019 | 0.0855 | 306 |
| H2: Consumer Spending & Revenue Growth | cpiaucsl_yoy_pct | 1.2756 | 0.8610 | 1.4816 | 0.1395 | 0.0855 | 306 |
| H2: Consumer Spending & Revenue Growth | unrate_level | 0.4844 | 0.5242 | 0.9241 | 0.3562 | 0.0855 | 306 |
| H2: Consumer Spending & Revenue Growth | tech_x_pce_yoy_pct | -0.0068 | 0.0978 | -0.0693 | 0.9448 | 0.0855 | 306 |
| H2: Consumer Spending & Revenue Growth | log_assets | -4.2264 | 2.9576 | -1.4290 | 0.1541 | 0.0855 | 306 |
| H3: Interest Rates & CapEx Intensity | fedfunds_level | -0.3926 | 0.3046 | -1.2888 | 0.1984 | 0.0634 | 330 |
| H3: Interest Rates & CapEx Intensity | dgs10_level | 0.6430 | 0.5635 | 1.1411 | 0.2547 | 0.0634 | 330 |
| H3: Interest Rates & CapEx Intensity | gdpc1_yoy_pct | -0.0545 | 0.0473 | -1.1523 | 0.2501 | 0.0634 | 330 |
| H3: Interest Rates & CapEx Intensity | operating_margin_pct_w | 0.0086 | 0.0392 | 0.2205 | 0.8256 | 0.0634 | 330 |
| H3: Interest Rates & CapEx Intensity | tech_x_fedfunds_level | 0.6362 | 0.5600 | 1.1360 | 0.2568 | 0.0634 | 330 |
| H3: Interest Rates & CapEx Intensity | log_assets | -0.1311 | 1.8564 | -0.0706 | 0.9437 | 0.0634 | 330 |
| H4: Exchange Rates & Corporate Revenue | dtwexbgs_yoy_pct | -0.5586 | 0.1648 | -3.3902 | 0.0008 | 0.2398 | 306 |
| H4: Exchange Rates & Corporate Revenue | gdpc1_yoy_pct | -1.3536 | 0.3900 | -3.4703 | 0.0006 | 0.2398 | 306 |
| H4: Exchange Rates & Corporate Revenue | pce_yoy_pct | 0.8271 | 0.2093 | 3.9514 | 0.0001 | 0.2398 | 306 |
| H4: Exchange Rates & Corporate Revenue | tech_x_dtwexbgs_yoy_pct | -0.0875 | 0.2978 | -0.2938 | 0.7691 | 0.2398 | 306 |
| H4: Exchange Rates & Corporate Revenue | log_assets | -6.3410 | 1.9478 | -3.2554 | 0.0013 | 0.2398 | 306 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | cpiaucsl_yoy_pct | -0.0875 | 0.3398 | -0.2574 | 0.7971 | 0.4086 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | pce_yoy_pct | -0.1378 | 0.0979 | -1.4075 | 0.1602 | 0.4086 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | fedfunds_level | -0.0393 | 0.2026 | -0.1937 | 0.8465 | 0.4086 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | dtwexbgs_yoy_pct | -0.2736 | 0.0691 | -3.9582 | 0.0001 | 0.4086 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | tech_x_cpiaucsl_yoy_pct | 0.7414 | 0.6372 | 1.1636 | 0.2455 | 0.4086 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | tech_x_fedfunds_level | 1.7715 | 0.7815 | 2.2668 | 0.0241 | 0.4086 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | log_assets | 4.4125 | 2.0238 | 2.1804 | 0.0300 | 0.4086 | 330 |


### 4.2 Two-Way Fixed Effects (Entity + Time FE: Sector Interaction Terms)
| specification | variable | coef | std_err | t_stat | p_value | r2_within | n_obs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H1: Inflation & Profit Margins | tech_x_cpiaucsl_yoy_pct | 1.0536 | 0.7122 | 1.4794 | 0.1402 | 0.2932 | 330 |
| H1: Inflation & Profit Margins | log_assets | 5.3228 | 1.9228 | 2.7682 | 0.0060 | 0.2932 | 330 |
| H2: Consumer Spending & Revenue Growth | tech_x_pce_yoy_pct | 0.1112 | 0.1192 | 0.9329 | 0.3518 | -0.0307 | 306 |
| H2: Consumer Spending & Revenue Growth | log_assets | -7.1368 | 2.8029 | -2.5463 | 0.0115 | -0.0307 | 306 |
| H3: Interest Rates & CapEx Intensity | operating_margin_pct_w | -0.0099 | 0.0396 | -0.2506 | 0.8023 | 0.0451 | 330 |
| H3: Interest Rates & CapEx Intensity | tech_x_fedfunds_level | 0.8554 | 0.8851 | 0.9665 | 0.3347 | 0.0451 | 330 |
| H3: Interest Rates & CapEx Intensity | log_assets | -0.8765 | 1.9318 | -0.4537 | 0.6504 | 0.0451 | 330 |
| H4: Exchange Rates & Corporate Revenue | tech_x_dtwexbgs_yoy_pct | -0.1301 | 0.3185 | -0.4085 | 0.6833 | -0.0057 | 306 |
| H4: Exchange Rates & Corporate Revenue | log_assets | -7.3236 | 2.1906 | -3.3432 | 0.0010 | -0.0057 | 306 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | tech_x_cpiaucsl_yoy_pct | 1.0581 | 0.6215 | 1.7027 | 0.0898 | 0.3568 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | tech_x_fedfunds_level | 2.2784 | 0.8855 | 2.5729 | 0.0106 | 0.3568 | 330 |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | log_assets | 1.6936 | 2.1681 | 0.7811 | 0.4354 | 0.3568 | 330 |


### 4.3 Hausman Specification Tests (Entity FE vs. Random Effects)
| specification | chi2_stat | df | p_value | preferred_model |
| --- | --- | --- | --- | --- |
| H1: Inflation & Profit Margins | 0.3398 | 6 | 0.9993 | Random Effects consistent (fail to reject H0) |
| H2: Consumer Spending & Revenue Growth | 3.8495 | 6 | 0.6970 | Random Effects consistent (fail to reject H0) |
| H3: Interest Rates & CapEx Intensity | 4.1306 | 6 | 0.6590 | Random Effects consistent (fail to reject H0) |
| H4: Exchange Rates & Corporate Revenue | 11.63 | 5 | 0.0402 | Entity Fixed Effects preferred (reject RE consistency) |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | 0.0148 | 7 | 1.0000 | Random Effects consistent (fail to reject H0) |


---

## 5. Diagnostic & Stationarity Tests

### 5.1 Variance Inflation Factors (Multicollinearity)
| variable | vif | specification |
| --- | --- | --- |
| cpiaucsl_yoy_pct | 5.4600 | H1: Inflation & Profit Margins |
| ppiaco_yoy_pct | 4.1460 | H1: Inflation & Profit Margins |
| fedfunds_level | 2.0650 | H1: Inflation & Profit Margins |
| unrate_level | 1.6220 | H1: Inflation & Profit Margins |
| tech_dummy | 2.8440 | H1: Inflation & Profit Margins |
| tech_x_cpiaucsl_yoy_pct | 3.9170 | H1: Inflation & Profit Margins |
| log_assets | 1.1600 | H1: Inflation & Profit Margins |
| pce_yoy_pct | 44.00 | H2: Consumer Spending & Revenue Growth |
| gdpc1_yoy_pct | 28.70 | H2: Consumer Spending & Revenue Growth |
| cpiaucsl_yoy_pct | 12.09 | H2: Consumer Spending & Revenue Growth |
| unrate_level | 2.5020 | H2: Consumer Spending & Revenue Growth |
| tech_dummy | 2.8540 | H2: Consumer Spending & Revenue Growth |
| tech_x_pce_yoy_pct | 3.8240 | H2: Consumer Spending & Revenue Growth |
| log_assets | 1.1280 | H2: Consumer Spending & Revenue Growth |
| fedfunds_level | 5.0010 | H3: Interest Rates & CapEx Intensity |
| dgs10_level | 4.0910 | H3: Interest Rates & CapEx Intensity |
| gdpc1_yoy_pct | 1.0530 | H3: Interest Rates & CapEx Intensity |
| operating_margin_pct_w | 1.4270 | H3: Interest Rates & CapEx Intensity |
| tech_dummy | 1.9450 | H3: Interest Rates & CapEx Intensity |
| tech_x_fedfunds_level | 3.1330 | H3: Interest Rates & CapEx Intensity |
| log_assets | 1.3860 | H3: Interest Rates & CapEx Intensity |
| dtwexbgs_yoy_pct | 2.0850 | H4: Exchange Rates & Corporate Revenue |
| gdpc1_yoy_pct | 4.4310 | H4: Exchange Rates & Corporate Revenue |
| pce_yoy_pct | 4.4530 | H4: Exchange Rates & Corporate Revenue |
| tech_dummy | 1.3040 | H4: Exchange Rates & Corporate Revenue |
| tech_x_dtwexbgs_yoy_pct | 2.1980 | H4: Exchange Rates & Corporate Revenue |
| log_assets | 1.1410 | H4: Exchange Rates & Corporate Revenue |
| cpiaucsl_yoy_pct | 3.2840 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| pce_yoy_pct | 2.1660 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| fedfunds_level | 2.2410 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| dtwexbgs_yoy_pct | 1.1310 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| tech_dummy | 3.2140 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| tech_x_cpiaucsl_yoy_pct | 4.1940 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| tech_x_fedfunds_level | 3.2420 | H5: Integrated Macro & Sector Interaction (Operating Margin) |
| log_assets | 1.1820 | H5: Integrated Macro & Sector Interaction (Operating Margin) |


### 5.2 Residual Heteroskedasticity & Autocorrelation Diagnostics
| model_label | test_name | statistic | p_value | conclusion |
| --- | --- | --- | --- | --- |
| H1: Inflation & Profit Margins | Breusch-Pagan Heteroskedasticity | 72.58 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H1: Inflation & Profit Margins | White Heteroskedasticity | 103.36 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H1: Inflation & Profit Margins | Durbin-Watson Autocorrelation | 0.4470 | N/A | Positive serial correlation (DW < 1.5) |
| H1: Inflation & Profit Margins | Wooldridge Panel Serial Correlation | 0.0234 | 0.8843 | No panel serial correlation (fail to reject H0) |
| H2: Consumer Spending & Revenue Growth | Breusch-Pagan Heteroskedasticity | 21.92 | 0.0026 | Heteroskedasticity detected (reject H0) |
| H2: Consumer Spending & Revenue Growth | White Heteroskedasticity | 58.05 | 0.0023 | Heteroskedasticity detected (reject H0) |
| H2: Consumer Spending & Revenue Growth | Durbin-Watson Autocorrelation | 0.4637 | N/A | Positive serial correlation (DW < 1.5) |
| H2: Consumer Spending & Revenue Growth | Wooldridge Panel Serial Correlation | 4.6445 | 0.0837 | No panel serial correlation (fail to reject H0) |
| H3: Interest Rates & CapEx Intensity | Breusch-Pagan Heteroskedasticity | 81.90 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H3: Interest Rates & CapEx Intensity | White Heteroskedasticity | 216.90 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H3: Interest Rates & CapEx Intensity | Durbin-Watson Autocorrelation | 0.3238 | N/A | Positive serial correlation (DW < 1.5) |
| H3: Interest Rates & CapEx Intensity | Wooldridge Panel Serial Correlation | 7.6985 | 0.0392 | Serial correlation detected (reject H0) |
| H4: Exchange Rates & Corporate Revenue | Breusch-Pagan Heteroskedasticity | 35.18 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H4: Exchange Rates & Corporate Revenue | White Heteroskedasticity | 53.09 | 0.0004 | Heteroskedasticity detected (reject H0) |
| H4: Exchange Rates & Corporate Revenue | Durbin-Watson Autocorrelation | 0.4964 | N/A | Positive serial correlation (DW < 1.5) |
| H4: Exchange Rates & Corporate Revenue | Wooldridge Panel Serial Correlation | 4.9324 | 0.0770 | No panel serial correlation (fail to reject H0) |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | Breusch-Pagan Heteroskedasticity | 88.43 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | White Heteroskedasticity | 131.11 | 0.0000 | Heteroskedasticity detected (reject H0) |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | Durbin-Watson Autocorrelation | 0.4656 | N/A | Positive serial correlation (DW < 1.5) |
| H5: Integrated Macro & Sector Interaction (Operating Margin) | Wooldridge Panel Serial Correlation | 0.0021 | 0.9652 | No panel serial correlation (fail to reject H0) |


### 5.3 Unit-Root & Stationarity Tests (ADF & KPSS)
| series_name | n_obs | adf_stat | adf_p_value | kpss_stat | kpss_p_value | stationarity_verdict |
| --- | --- | --- | --- | --- | --- | --- |
| cpiaucsl_yoy_pct | 55 | -1.7320 | 0.4147 | 0.4964 | 0.0425 | Non-stationary (Unit root likely) |
| ppiaco_yoy_pct | 55 | -2.2999 | 0.1720 | 0.2221 | 0.1000 | Borderline / Mixed evidence |
| fedfunds_level | 55 | -1.9482 | 0.3097 | 0.7756 | 0.0100 | Non-stationary (Unit root likely) |
| gdpc1_yoy_pct | 55 | -3.5339 | 0.0072 | 0.0506 | 0.1000 | Stationary (ADF & KPSS agree) |
| pce_yoy_pct | 55 | -2.3945 | 0.1433 | 0.2760 | 0.1000 | Borderline / Mixed evidence |
| unrate_level | 55 | -3.6741 | 0.0045 | 0.3554 | 0.0964 | Stationary (ADF & KPSS agree) |
| dgs10_level | 55 | -0.8308 | 0.8099 | 0.5744 | 0.0250 | Non-stationary (Unit root likely) |
| dtwexbgs_yoy_pct | 55 | -3.9143 | 0.0019 | 0.2675 | 0.1000 | Stationary (ADF & KPSS agree) |
| panel_mean_revenue_yoy_pct | 51 | -2.3424 | 0.1586 | 0.2052 | 0.1000 | Borderline / Mixed evidence |
| panel_mean_operating_margin_pct | 55 | -1.0773 | 0.7240 | 1.0362 | 0.0100 | Non-stationary (Unit root likely) |
| panel_mean_capex_intensity_pct | 55 | 2.9866 | 1.0000 | 0.4930 | 0.0432 | Non-stationary (Unit root likely) |


---

## 6. Limitations & Methodological Caveats

1. **Cross-Sectional Sample Size ($N_{firms} = 6$):** With 6 large-cap U.S. firms over 55 quarters ($N = 330$ firm-quarters), entity-clustered standard errors have small cluster count ($G = 6$), which warrants conservative interpretation of asymptotic $p$-values.
2. **Non-Causal Observational Design:** Macro variables evolve endogenously with aggregate corporate earnings; coefficients reflect conditional historical co-movement rather than structural policy effects.
3. **Accounting Regime Transitions:** ASC 606 revenue recognition (2018) and Tax Cuts and Jobs Act (2017Q4) introduce discrete reporting shifts across companies, partially mitigated via 1%/99% winsorization and entity fixed effects.
4. **Multicollinearity Among Macro Series:** Co-movement between `CPIAUCSL` and `PPIACO` or `FEDFUNDS` and `DGS10` produces elevated VIFs in joint regressions, underscoring the need to inspect single-channel and parsimonious specifications alongside full models.

---

## 7. Reproducibility Instructions

```bash
cd /Users/sanskritipradhan/finance-os
.venv/bin/python3 -m src.run_all
.venv/bin/python3 -m src.reporting.excel_report
.venv/bin/python3 -m src.reporting.docs_generator
.venv/bin/pytest -q
```
