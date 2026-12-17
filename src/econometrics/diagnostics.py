"""Formal econometric diagnostic tests: VIF, heteroskedasticity, autocorrelation, and unit roots."""

from __future__ import annotations

from typing import Any
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan, het_white
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson
from statsmodels.tsa.stattools import adfuller, kpss


def compute_vif(X: pd.DataFrame) -> pd.DataFrame:
    """Compute Variance Inflation Factors (VIF) for design matrix columns (excluding constant)."""
    X_clean = X.dropna().copy()
    cols = [c for c in X_clean.columns if c.lower() not in {"const", "intercept"}]
    if len(cols) < 2 or len(X_clean) <= len(cols) + 1:
        return pd.DataFrame(columns=["variable", "vif"])

    X_num = sm.add_constant(X_clean[cols].astype(float), has_constant="add")
    rows: list[dict[str, Any]] = []
    for idx, col_name in enumerate(X_num.columns):
        if col_name == "const":
            continue
        try:
            vif_val = float(variance_inflation_factor(X_num.values, idx))
        except Exception:
            vif_val = np.nan
        rows.append({"variable": col_name, "vif": round(vif_val, 3) if pd.notna(vif_val) else np.nan})
    return pd.DataFrame(rows)


def run_residual_diagnostics(
    y: pd.Series,
    X: pd.DataFrame,
    entity_col: pd.Series | None = None,
    time_col: pd.Series | None = None,
    model_label: str = "Pooled_OLS",
) -> list[dict[str, Any]]:
    """Run Breusch-Pagan, White, Durbin-Watson, and Wooldridge panel serial correlation tests."""
    df = pd.concat([y.rename("y"), X], axis=1)
    if entity_col is not None:
        df["_entity"] = entity_col
    if time_col is not None:
        df["_time"] = time_col
    df = df.dropna()
    if len(df) < 20:
        return []

    y_clean = df["y"].astype(float)
    X_cols = [c for c in X.columns if c in df.columns]
    X_clean = sm.add_constant(df[X_cols].astype(float), has_constant="add")
    ols = sm.OLS(y_clean, X_clean).fit()
    resid = ols.resid

    results: list[dict[str, Any]] = []

    # 1. Breusch-Pagan
    try:
        bp_stat, bp_pval, _, _ = het_breuschpagan(resid, X_clean)
        results.append(
            {
                "model_label": model_label,
                "test_name": "Breusch-Pagan Heteroskedasticity",
                "statistic": round(float(bp_stat), 4),
                "p_value": round(float(bp_pval), 6),
                "conclusion": "Heteroskedasticity detected (reject H0)" if bp_pval < 0.05 else "Homoskedastic (fail to reject H0)",
            }
        )
    except Exception:
        pass

    # 2. White test
    try:
        w_stat, w_pval, _, _ = het_white(resid, X_clean)
        results.append(
            {
                "model_label": model_label,
                "test_name": "White Heteroskedasticity",
                "statistic": round(float(w_stat), 4),
                "p_value": round(float(w_pval), 6),
                "conclusion": "Heteroskedasticity detected (reject H0)" if w_pval < 0.05 else "Homoskedastic (fail to reject H0)",
            }
        )
    except Exception:
        pass

    # 3. Durbin-Watson
    try:
        dw = float(durbin_watson(resid))
        results.append(
            {
                "model_label": model_label,
                "test_name": "Durbin-Watson Autocorrelation",
                "statistic": round(dw, 4),
                "p_value": np.nan,
                "conclusion": "Positive serial correlation (DW < 1.5)" if dw < 1.5 else ("Negative serial correlation (DW > 2.5)" if dw > 2.5 else "No strong autocorrelation (1.5 <= DW <= 2.5)"),
            }
        )
    except Exception:
        pass

    # 4. Wooldridge test for panel serial correlation (H0: rho(d_e_t, d_e_{t-1}) = -0.5)
    if "_entity" in df.columns and "_time" in df.columns:
        try:
            wdf = df[["_entity", "_time"]].copy()
            wdf["e"] = resid.values
            wdf = wdf.sort_values(["_entity", "_time"])
            wdf["de"] = wdf.groupby("_entity")["e"].diff()
            wdf["de_lag1"] = wdf.groupby("_entity")["de"].shift(1)
            wdf = wdf.dropna(subset=["de", "de_lag1"])
            if len(wdf) >= 15:
                mod_w = sm.OLS(wdf["de"], wdf[["de_lag1"]]).fit(
                    cov_type="cluster", cov_kwds={"groups": wdf["_entity"]}
                )
                rho_hat = float(mod_w.params["de_lag1"])
                se_hat = float(mod_w.bse["de_lag1"])
                t_val = (rho_hat + 0.5) / se_hat if se_hat > 0 else np.nan
                from scipy import stats
                p_val = float(2 * (1 - stats.t.cdf(abs(t_val), df=max(1, wdf["_entity"].nunique() - 1)))) if pd.notna(t_val) else np.nan
                results.append(
                    {
                        "model_label": model_label,
                        "test_name": "Wooldridge Panel Serial Correlation",
                        "statistic": round(float(t_val ** 2), 4) if pd.notna(t_val) else np.nan,
                        "p_value": round(p_val, 6) if pd.notna(p_val) else np.nan,
                        "conclusion": "Serial correlation detected (reject H0)" if pd.notna(p_val) and p_val < 0.05 else "No panel serial correlation (fail to reject H0)",
                    }
                )
        except Exception:
            pass

    return results


def run_stationarity_tests(series_dict: dict[str, pd.Series]) -> pd.DataFrame:
    """Run ADF and KPSS unit-root / stationarity tests on time series."""
    rows: list[dict[str, Any]] = []
    for name, s in series_dict.items():
        s_clean = s.dropna().astype(float)
        if len(s_clean) < 16:
            continue
        adf_stat, adf_p = np.nan, np.nan
        kpss_stat, kpss_p = np.nan, np.nan
        try:
            res_adf = adfuller(s_clean, autolag="AIC")
            adf_stat = float(res_adf[0])
            adf_p = float(res_adf[1])
        except Exception:
            pass
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                res_kpss = kpss(s_clean, regression="c", nlags="auto")
                kpss_stat = float(res_kpss[0])
                kpss_p = float(res_kpss[1])
        except Exception:
            pass

        adf_stationary = pd.notna(adf_p) and adf_p < 0.05
        kpss_stationary = pd.notna(kpss_p) and kpss_p >= 0.05
        if adf_stationary and kpss_stationary:
            verdict = "Stationary (ADF & KPSS agree)"
        elif adf_stationary or kpss_stationary:
            verdict = "Borderline / Mixed evidence"
        else:
            verdict = "Non-stationary (Unit root likely)"

        rows.append(
            {
                "series_name": name,
                "n_obs": int(len(s_clean)),
                "adf_stat": round(adf_stat, 4) if pd.notna(adf_stat) else np.nan,
                "adf_p_value": round(adf_p, 6) if pd.notna(adf_p) else np.nan,
                "kpss_stat": round(kpss_stat, 4) if pd.notna(kpss_stat) else np.nan,
                "kpss_p_value": round(kpss_p, 6) if pd.notna(kpss_p) else np.nan,
                "stationarity_verdict": verdict,
            }
        )
    return pd.DataFrame(rows)
