# Finance OS Model Validation Report

## 1. Quantitative Forecasting Out-of-Sample Leaderboard (Best Models by RMSE)
Evaluated via strict 8-quarter rolling-origin expanding-window backtest with zero data leakage.

| ticker | target_metric | model_name | eval_quarters | mae | rmse | mape_pct | forecast_bias |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PG | revenue | Historical_Growth_Baseline | 8 | 451,024,421.69 | 538,758,309.29 | 2.1000 | 265,949,196.78 |
| PG | total_operating_costs | SARIMA | 8 | 533,470,250.70 | 613,963,156.11 | 3.2100 | 149,881,322.87 |
| PG | free_cash_flow | Ridge_Macro_Regression | 8 | 370,593,357.80 | 455,031,660.17 | 9.7500 | 140,021,213.71 |
| CL | revenue | Ridge_Macro_Regression | 8 | 92,447,201.51 | 111,268,206.06 | 1.7900 | 48,290,208.57 |
| CL | total_operating_costs | Holt_Winters_ETS | 8 | 266,610,260.13 | 376,997,873.59 | 6.0400 | 47,395,328.53 |
| CL | free_cash_flow | SARIMA | 8 | 121,791,850.16 | 139,561,148.05 | 14.29 | -30,182,765.32 |
| KMB | revenue | Holt_Winters_ETS | 8 | 81,242,031.73 | 104,053,305.75 | 1.9600 | 65,504,526.21 |
| KMB | total_operating_costs | Holt_Winters_ETS | 8 | 111,850,700.34 | 144,326,870.72 | 3.1400 | 92,097,498.03 |
| KMB | free_cash_flow | Ridge_Macro_Regression | 8 | 85,237,853.37 | 101,610,642.41 | 25.83 | -51,391,093.55 |
| ADBE | revenue | Holt_Winters_ETS | 8 | 37,159,816.86 | 48,226,085.38 | 0.5900 | 36,978,395.62 |
| ADBE | total_operating_costs | Holt_Winters_ETS | 8 | 150,509,961.49 | 218,140,973.71 | 3.8600 | -16,481,270.74 |
| ADBE | free_cash_flow | Ridge_Macro_Regression | 8 | 413,768,519.49 | 522,394,761.74 | 16.71 | 64,988,841.10 |
| MSFT | revenue | SARIMA | 8 | 1,128,189,983.20 | 1,491,974,528.55 | 1.4500 | 622,680,697.36 |
| MSFT | total_operating_costs | Historical_Growth_Baseline | 8 | 912,563,152.22 | 1,061,933,358.10 | 2.1600 | 217,442,900.41 |
| MSFT | free_cash_flow | Random_Forest_ML | 8 | 2,754,237,524.93 | 3,328,421,580.16 | 18.82 | -267,165,760.96 |
| CRM | revenue | Holt_Winters_ETS | 8 | 136,513,990.70 | 165,965,763.78 | 1.2500 | 69,088,595.49 |
| CRM | total_operating_costs | SARIMA | 8 | 249,775,491.19 | 298,507,303.72 | 2.8500 | 55,795,257.12 |
| CRM | free_cash_flow | Holt_Winters_ETS | 8 | 452,992,668.54 | 659,217,185.81 | 27.23 | -116,777,877.54 |


## 2. Full Forecasting Evaluation Grid
| ticker | target_metric | model_name | mae | rmse | mape_pct | forecast_bias |
| --- | --- | --- | --- | --- | --- | --- |
| PG | revenue | Historical_Growth_Baseline | 451,024,421.69 | 538,758,309.29 | 2.1000 | 265,949,196.78 |
| PG | revenue | Ridge_Macro_Regression | 656,800,467.06 | 798,504,118.89 | 3.0200 | 427,271,141.26 |
| PG | revenue | Holt_Winters_ETS | 551,490,685.35 | 626,335,373.62 | 2.5800 | 71,608,444.91 |
| PG | revenue | SARIMA | 771,888,797.68 | 856,546,890.95 | 3.6400 | 105,004,682.53 |
| PG | revenue | Random_Forest_ML | 820,521,856.14 | 951,927,335.81 | 3.7500 | 608,114,402.55 |
| PG | total_operating_costs | Historical_Growth_Baseline | 613,011,465.14 | 751,399,563.27 | 3.7300 | 275,827,968.53 |
| PG | total_operating_costs | Ridge_Macro_Regression | 889,995,358.97 | 1,087,082,617.99 | 5.3300 | 889,995,358.97 |
| PG | total_operating_costs | Holt_Winters_ETS | 651,405,523.84 | 692,375,257.71 | 3.9400 | 44,762,702.44 |
| PG | total_operating_costs | SARIMA | 533,470,250.70 | 613,963,156.11 | 3.2100 | 149,881,322.87 |
| PG | total_operating_costs | Random_Forest_ML | 711,374,723.14 | 760,376,723.12 | 4.2800 | 516,572,088.84 |
| PG | free_cash_flow | Historical_Growth_Baseline | 457,550,309.18 | 613,307,423.85 | 12.22 | 90,667,913.45 |
| PG | free_cash_flow | Ridge_Macro_Regression | 370,593,357.80 | 455,031,660.17 | 9.7500 | 140,021,213.71 |
| PG | free_cash_flow | Holt_Winters_ETS | 467,626,882.59 | 526,935,805.87 | 12.87 | -104,197,665.68 |
| PG | free_cash_flow | SARIMA | 358,252,550.73 | 661,178,517.31 | 8.8200 | 101,660,131.54 |
| PG | free_cash_flow | Random_Forest_ML | 462,487,905.54 | 582,265,039.65 | 13.11 | -11,546,105.83 |
| CL | revenue | Historical_Growth_Baseline | 173,833,863.57 | 219,876,134.16 | 3.4000 | 8,838,062.81 |
| CL | revenue | Ridge_Macro_Regression | 92,447,201.51 | 111,268,206.06 | 1.7900 | 48,290,208.57 |
| CL | revenue | Holt_Winters_ETS | 106,291,544.84 | 136,185,035.06 | 2.1000 | -782,508.24 |
| CL | revenue | SARIMA | 129,838,385.62 | 143,819,474.57 | 2.5200 | 15,074,613.58 |
| CL | revenue | Random_Forest_ML | 138,674,974.21 | 156,795,142.04 | 2.6500 | 128,782,069.44 |
| CL | total_operating_costs | Historical_Growth_Baseline | 297,802,767.38 | 479,767,122.96 | 6.4800 | 141,328,140.95 |
| CL | total_operating_costs | Ridge_Macro_Regression | 269,805,294.45 | 414,625,530.77 | 5.9400 | 150,011,296.56 |
| CL | total_operating_costs | Holt_Winters_ETS | 266,610,260.13 | 376,997,873.59 | 6.0400 | 47,395,328.53 |
| CL | total_operating_costs | SARIMA | 344,374,382.33 | 493,049,877.35 | 7.6000 | 29,797,625.00 |
| CL | total_operating_costs | Random_Forest_ML | 238,182,681.00 | 442,543,202.19 | 5.0800 | 174,809,489.85 |
| CL | free_cash_flow | Historical_Growth_Baseline | 147,938,112.54 | 162,066,692.52 | 17.48 | -31,921,922.48 |
| CL | free_cash_flow | Ridge_Macro_Regression | 172,933,193.56 | 205,854,687.15 | 20.34 | 85,774,025.14 |
| CL | free_cash_flow | Holt_Winters_ETS | 137,115,364.22 | 168,768,200.95 | 17.15 | 14,285,969.64 |
| CL | free_cash_flow | SARIMA | 121,791,850.16 | 139,561,148.05 | 14.29 | -30,182,765.32 |
| CL | free_cash_flow | Random_Forest_ML | 170,074,550.00 | 214,338,213.24 | 20.41 | 84,992,184.37 |
| KMB | revenue | Historical_Growth_Baseline | 253,393,618.34 | 350,075,127.40 | 6.1400 | 242,092,369.38 |
| KMB | revenue | Ridge_Macro_Regression | 248,770,477.03 | 275,074,422.05 | 6.0400 | -248,770,477.03 |
| KMB | revenue | Holt_Winters_ETS | 81,242,031.73 | 104,053,305.75 | 1.9600 | 65,504,526.21 |
| KMB | revenue | SARIMA | 202,477,427.89 | 301,468,857.57 | 4.9200 | 176,865,986.69 |
| KMB | revenue | Random_Forest_ML | 201,816,286.48 | 257,208,295.32 | 4.9100 | -201,816,286.48 |
| KMB | total_operating_costs | Historical_Growth_Baseline | 335,786,721.85 | 462,320,802.16 | 9.5500 | 331,598,018.14 |
| KMB | total_operating_costs | Ridge_Macro_Regression | 224,157,380.52 | 266,028,729.19 | 6.4100 | -224,157,380.52 |
| KMB | total_operating_costs | Holt_Winters_ETS | 111,850,700.34 | 144,326,870.72 | 3.1400 | 92,097,498.03 |
| KMB | total_operating_costs | SARIMA | 320,040,834.94 | 419,459,321.55 | 9.1400 | 221,152,006.10 |
| KMB | total_operating_costs | Random_Forest_ML | 205,338,270.59 | 245,303,540.92 | 5.8700 | -188,861,951.15 |
| KMB | free_cash_flow | Historical_Growth_Baseline | 195,996,085.64 | 240,649,214.91 | 47.05 | -50,490,931.20 |
| KMB | free_cash_flow | Ridge_Macro_Regression | 85,237,853.37 | 101,610,642.41 | 25.83 | -51,391,093.55 |
| KMB | free_cash_flow | Holt_Winters_ETS | 147,019,338.66 | 231,888,111.34 | 76.65 | -145,423,549.98 |
| KMB | free_cash_flow | SARIMA | 227,993,526.30 | 274,676,087.60 | 57.84 | -1,041,095.92 |
| KMB | free_cash_flow | Random_Forest_ML | 125,809,055.21 | 152,607,176.40 | 38.36 | -91,114,505.61 |
| ADBE | revenue | Historical_Growth_Baseline | 44,021,619.78 | 61,388,728.96 | 0.6800 | 34,205,268.29 |
| ADBE | revenue | Ridge_Macro_Regression | 47,304,002.27 | 53,443,597.70 | 0.7700 | -5,242,144.34 |
| ADBE | revenue | Holt_Winters_ETS | 37,159,816.86 | 48,226,085.38 | 0.5900 | 36,978,395.62 |
| ADBE | revenue | SARIMA | 42,588,035.65 | 51,581,584.98 | 0.6800 | 38,171,669.90 |
| ADBE | revenue | Random_Forest_ML | 364,299,848.21 | 370,740,351.14 | 5.9000 | 364,299,848.21 |
| ADBE | total_operating_costs | Historical_Growth_Baseline | 240,565,524.36 | 406,736,789.84 | 6.4200 | -56,662,462.85 |
| ADBE | total_operating_costs | Ridge_Macro_Regression | 193,350,410.60 | 274,362,752.64 | 4.9900 | 24,419,200.22 |
| ADBE | total_operating_costs | Holt_Winters_ETS | 150,509,961.49 | 218,140,973.71 | 3.8600 | -16,481,270.74 |
| ADBE | total_operating_costs | SARIMA | 368,358,719.63 | 503,122,374.49 | 9.7900 | 92,607,257.96 |
| ADBE | total_operating_costs | Random_Forest_ML | 275,068,625.50 | 320,430,309.04 | 6.7500 | 225,506,833.83 |
| ADBE | free_cash_flow | Historical_Growth_Baseline | 647,638,341.00 | 817,927,919.12 | 25.17 | 155,811,830.64 |
| ADBE | free_cash_flow | Ridge_Macro_Regression | 413,768,519.49 | 522,394,761.74 | 16.71 | 64,988,841.10 |
| ADBE | free_cash_flow | Holt_Winters_ETS | 484,241,430.55 | 624,241,721.84 | 19.01 | 83,993,814.21 |
| ADBE | free_cash_flow | SARIMA | 490,161,710.22 | 635,304,233.13 | 20.18 | 37,129,695.67 |
| ADBE | free_cash_flow | Random_Forest_ML | 500,786,224.72 | 651,002,152.15 | 18.31 | 370,290,260.23 |
| MSFT | revenue | Historical_Growth_Baseline | 1,421,375,976.32 | 1,691,450,338.42 | 1.8800 | 310,744,718.83 |
| MSFT | revenue | Ridge_Macro_Regression | 1,452,559,811.30 | 1,669,634,576.27 | 1.8100 | 552,162,997.17 |
| MSFT | revenue | Holt_Winters_ETS | 1,866,015,652.03 | 2,058,694,895.51 | 2.3100 | 977,857,952.30 |
| MSFT | revenue | SARIMA | 1,128,189,983.20 | 1,491,974,528.55 | 1.4500 | 622,680,697.36 |
| MSFT | revenue | Random_Forest_ML | 6,619,593,062.50 | 7,008,594,966.24 | 8.1400 | 6,619,593,062.50 |
| MSFT | total_operating_costs | Historical_Growth_Baseline | 912,563,152.22 | 1,061,933,358.10 | 2.1600 | 217,442,900.41 |
| MSFT | total_operating_costs | Ridge_Macro_Regression | 1,129,629,724.14 | 1,456,007,968.47 | 2.5700 | 916,475,126.36 |
| MSFT | total_operating_costs | Holt_Winters_ETS | 1,480,953,383.65 | 1,912,518,640.74 | 3.3900 | 1,291,774,561.13 |
| MSFT | total_operating_costs | SARIMA | 984,835,738.39 | 1,288,047,038.23 | 2.3200 | 294,888,004.29 |
| MSFT | total_operating_costs | Random_Forest_ML | 2,947,336,336.31 | 3,397,273,515.01 | 6.7800 | 2,947,336,336.31 |
| MSFT | free_cash_flow | Historical_Growth_Baseline | 3,966,370,950.65 | 4,455,828,687.19 | 26.13 | -1,271,416,335.96 |
| MSFT | free_cash_flow | Ridge_Macro_Regression | 4,209,992,825.04 | 4,717,312,443.95 | 36.76 | -2,982,860,093.70 |
| MSFT | free_cash_flow | Holt_Winters_ETS | 3,893,580,546.75 | 4,461,579,559.06 | 31.59 | -1,608,982,789.56 |
| MSFT | free_cash_flow | SARIMA | 3,517,458,535.79 | 3,958,646,567.43 | 30.58 | -1,033,666,647.68 |
| MSFT | free_cash_flow | Random_Forest_ML | 2,754,237,524.93 | 3,328,421,580.16 | 18.82 | -267,165,760.96 |
| CRM | revenue | Historical_Growth_Baseline | 185,161,101.31 | 230,484,766.01 | 1.7100 | 120,501,198.73 |
| CRM | revenue | Ridge_Macro_Regression | 148,836,897.45 | 193,505,344.90 | 1.3900 | 10,460,038.09 |
| CRM | revenue | Holt_Winters_ETS | 136,513,990.70 | 165,965,763.78 | 1.2500 | 69,088,595.49 |
| CRM | revenue | SARIMA | 164,018,726.40 | 204,096,476.78 | 1.4900 | 81,152,044.49 |
| CRM | revenue | Random_Forest_ML | 579,064,902.78 | 630,161,732.65 | 5.3600 | 579,064,902.78 |
| CRM | total_operating_costs | Historical_Growth_Baseline | 287,962,414.60 | 352,120,908.25 | 3.3000 | 233,593,641.91 |
| CRM | total_operating_costs | Ridge_Macro_Regression | 217,109,443.01 | 340,070,627.53 | 2.4800 | 65,887,430.08 |
| CRM | total_operating_costs | Holt_Winters_ETS | 288,358,217.98 | 398,493,534.31 | 3.2800 | 111,190,607.24 |
| CRM | total_operating_costs | SARIMA | 249,775,491.19 | 298,507,303.72 | 2.8500 | 55,795,257.12 |
| CRM | total_operating_costs | Random_Forest_ML | 504,591,835.04 | 627,054,282.35 | 5.8200 | 504,591,835.04 |
| CRM | free_cash_flow | Historical_Growth_Baseline | 707,343,270.15 | 840,006,439.98 | 31.25 | -272,643,342.97 |
| CRM | free_cash_flow | Ridge_Macro_Regression | 655,786,915.85 | 781,888,741.79 | 35.59 | -442,883,136.55 |
| CRM | free_cash_flow | Holt_Winters_ETS | 452,992,668.54 | 659,217,185.81 | 27.23 | -116,777,877.54 |
| CRM | free_cash_flow | SARIMA | 638,328,116.36 | 744,286,088.27 | 33.37 | -125,788,146.44 |
| CRM | free_cash_flow | Random_Forest_ML | 624,994,246.11 | 734,890,582.70 | 27.46 | 208,898,400.78 |


## 3. FP&A Simulated Budget Backtest Accuracy (Trailing 8 Quarters)
| ticker | eval_quarters | revenue_mae_usd | revenue_rmse_usd | revenue_mape_pct | revenue_bias_usd | opinc_mae_usd |
| --- | --- | --- | --- | --- | --- | --- |
| PG | 8 | 454,381,394.76 | 570,105,329.49 | 2.1800 | 226,005,261.21 | 523,518,490.48 |
| CL | 8 | 171,219,036.38 | 218,511,457.94 | 3.3600 | 17,883,573.63 | 213,671,162.62 |
| KMB | 8 | 205,422,076.02 | 251,684,638.12 | 5.0500 | 76,869,598.24 | 97,094,588.18 |
| ADBE | 8 | 40,407,672.52 | 56,361,701.19 | 0.6300 | 30,978,329.24 | 116,533,210.62 |
| MSFT | 8 | 1,434,018,349.03 | 1,675,041,142.85 | 1.8900 | 469,369,897.96 | 1,366,510,226.68 |
| CRM | 8 | 181,098,942.88 | 221,378,963.23 | 1.7000 | 107,134,168.12 | 198,218,745.92 |


## 4. Monte Carlo Baseline Risk Summary (2,000 Simulations)
| ticker | metric | p05 | p50 | p95 | mean | std | prob_negative_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PG | Revenue | 86,566,431,385.04 | 90,780,370,371.31 | 94,904,372,005.97 | 90,766,049,855.84 | 2,522,258,208.40 | 0.0000 |
| PG | Operating Income | 16,190,031,171.07 | 20,643,616,384.40 | 25,023,452,015.28 | 20,574,657,965.28 | 2,684,104,642.81 | 0.0000 |
| PG | Free Cash Flow | 12,159,323,398.22 | 16,892,956,546.10 | 21,270,868,950.14 | 16,844,632,875.14 | 2,725,060,661.67 | 0.0000 |
| CL | Revenue | 21,112,883,590.45 | 22,300,250,566.70 | 23,491,006,578.14 | 22,298,745,404.21 | 722,005,773.40 | 0.0000 |
| CL | Operating Income | 2,220,433,636.96 | 4,189,502,960.97 | 6,321,578,158.56 | 4,195,737,648.38 | 1,235,685,329.76 | 0.1000 |
| CL | Free Cash Flow | 2,339,595,316.41 | 5,070,607,507.65 | 7,987,889,447.25 | 5,091,783,750.32 | 1,709,733,982.37 | 0.1000 |
| KMB | Revenue | 14,030,568,108.43 | 16,245,538,397.38 | 18,425,582,336.93 | 16,261,734,243.41 | 1,349,720,681.40 | 0.0000 |
| KMB | Operating Income | 1,370,803,989.16 | 2,292,689,393.12 | 3,220,696,343.84 | 2,295,762,106.45 | 564,856,837.25 | 0.0000 |
| KMB | Free Cash Flow | 973,984,703.38 | 2,343,372,985.78 | 3,663,420,130.90 | 2,341,424,864.72 | 822,968,248.36 | 0.4000 |
| ADBE | Revenue | 27,402,568,175.45 | 29,366,307,259.58 | 31,446,181,190.89 | 29,402,886,519.56 | 1,222,722,865.12 | 0.0000 |
| ADBE | Operating Income | 8,132,520,060.88 | 10,210,895,646.51 | 12,476,135,334.21 | 10,262,909,643.67 | 1,330,639,679.58 | 0.0000 |
| ADBE | Free Cash Flow | 8,998,307,770.27 | 11,421,123,779.71 | 14,051,282,607.18 | 11,488,942,682.32 | 1,547,580,826.24 | 0.0000 |
| MSFT | Revenue | 373,514,008,268.41 | 399,986,665,455.32 | 427,981,121,167.62 | 400,115,427,659.36 | 16,460,034,673.52 | 0.0000 |
| MSFT | Operating Income | 152,274,107,908.00 | 176,243,220,161.30 | 203,244,307,344.81 | 176,687,007,391.53 | 15,302,588,144.54 | 0.0000 |
| MSFT | Free Cash Flow | 99,207,877,262.93 | 130,418,955,715.43 | 167,503,002,298.61 | 131,388,469,806.70 | 20,181,587,500.64 | 0.0000 |
| CRM | Revenue | 47,343,546,263.22 | 51,867,150,548.85 | 56,441,391,350.96 | 51,881,887,820.92 | 2,853,201,543.52 | 0.0000 |
| CRM | Operating Income | -902,322,047.24 | 6,545,684,507.93 | 12,969,750,120.22 | 6,316,511,617.20 | 4,201,700,759.31 | 7.8000 |
| CRM | Free Cash Flow | -2,501,384,221.14 | 9,641,175,043.13 | 20,290,641,958.64 | 9,277,975,931.50 | 6,925,722,950.90 | 9.8000 |


## 5. Statistical Outlier Summary (Non-Fraud)
Total observations screened: 330 | Statistical outliers flagged: 44

| ticker | calendar_quarter | classification_label | detection_method | max_abs_zscore | trigger_drivers |
| --- | --- | --- | --- | --- | --- |
| PG | 2013Q2 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.5780 | capex_intensity_pct (z=+2.58) |
| PG | 2013Q3 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 3.2200 | fcf_margin_pct (z=-3.22) |
| PG | 2015Q1 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.5880 | revenue_yoy_pct (z=-2.59) |
| PG | 2015Q2 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 2.8960 | revenue_yoy_pct (z=-2.90) |
| PG | 2016Q2 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.7640 | capex_intensity_pct (z=+2.76) |
| PG | 2016Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 3.6530 | net_margin_pct (z=+3.65) |
| PG | 2019Q2 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 6.3610 | operating_margin_pct (z=-6.36); net_margin_pct (z=-5.61) |
| PG | 2019Q3 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.5110 | accruals_ratio (z=-2.51) |
| PG | 2019Q4 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.5530 | accruals_ratio (z=-2.55) |
| PG | 2020Q1 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.7060 | accruals_ratio (z=-2.71) |
| PG | 2020Q4 | Statistical Outlier (Non-Fraud) | Isolation Forest | 2.2920 | Multivariate distribution tail |
| CL | 2014Q4 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.8590 | capex_intensity_pct (z=+2.86) |
| CL | 2015Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 4.9190 | operating_margin_pct (z=-4.26); net_margin_pct (z=-4.92); capex_intensity_pct (z=+2.56) |
| CL | 2021Q4 | Statistical Outlier (Non-Fraud) | Isolation Forest | 2.1790 | Multivariate distribution tail |
| CL | 2022Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 2.8670 | operating_margin_pct (z=-2.87); net_margin_pct (z=-2.56) |
| CL | 2025Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 3.3240 | operating_margin_pct (z=-3.32); net_margin_pct (z=-2.73) |
| KMB | 2014Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 3.6160 | revenue_yoy_pct (z=-3.62); operating_margin_pct (z=-2.59) |
| KMB | 2015Q1 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.8800 | fcf_margin_pct (z=-2.88) |
| KMB | 2015Q2 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 4.9460 | operating_margin_pct (z=-4.95); net_margin_pct (z=-2.89) |
| KMB | 2015Q4 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 3.1350 | revenue_yoy_pct (z=+3.14) |
| KMB | 2020Q2 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 3.0130 | fcf_margin_pct (z=+3.01) |
| KMB | 2024Q3 | Statistical Outlier (Non-Fraud) | Isolation Forest | 2.1750 | Multivariate distribution tail |
| KMB | 2025Q4 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.8110 | capex_intensity_pct (z=+2.81) |
| KMB | 2026Q1 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 3.0990 | capex_intensity_pct (z=+3.10) |
| KMB | 2026Q3 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 5.3410 | net_margin_pct (z=+5.34) |
| ADBE | 2014Q1 | Statistical Outlier (Non-Fraud) | Isolation Forest | 2.3080 | Multivariate distribution tail |
| ADBE | 2014Q3 | Statistical Outlier (Non-Fraud) | Isolation Forest | 2.2460 | Multivariate distribution tail |
| ADBE | 2015Q1 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 2.6970 | fcf_margin_pct (z=-2.70) |
| ADBE | 2020Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 4.0260 | net_margin_pct (z=+4.03); accruals_ratio (z=+3.00) |
| ADBE | 2021Q1 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.7490 | accruals_ratio (z=+2.75) |
| MSFT | 2015Q2 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 4.6750 | operating_margin_pct (z=-4.68); net_margin_pct (z=-3.81) |
| MSFT | 2015Q3 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.8950 | revenue_yoy_pct (z=-2.90) |
| MSFT | 2015Q4 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.6500 | revenue_yoy_pct (z=-2.65) |
| MSFT | 2016Q2 | Statistical Outlier (Non-Fraud) | Isolation Forest | 2.2880 | Multivariate distribution tail |
| MSFT | 2017Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 4.4540 | net_margin_pct (z=-4.45) |
| MSFT | 2025Q4 | Statistical Outlier (Non-Fraud) | Both (Z-Score & Isolation Forest) | 2.6330 | capex_intensity_pct (z=+2.63) |
| MSFT | 2026Q1 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.6900 | capex_intensity_pct (z=+2.69) |
| MSFT | 2026Q2 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 2.9800 | capex_intensity_pct (z=+2.98) |
| MSFT | 2026Q3 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 3.3120 | capex_intensity_pct (z=+3.31) |
| CRM | 2013Q2 | Statistical Outlier (Non-Fraud) | Z-Score Threshold | 3.6130 | capex_intensity_pct (z=+3.61) |

