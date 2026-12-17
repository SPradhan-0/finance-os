"""Panel econometric models testing macro-financial linkages across industries."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from linearmodels.panel import PanelOLS, PooledOLS, RandomEffects

from src.econometrics.diagnostics import (
    compute_vif,
    run_residual_diagnostics,
    run_stationarity_tests,
)


def _quarter_to_period_index(q_str: str) -> pd.Period:
    return pd.Period(q_str, freq="Q")


def prepare_econometric_panel(
    panel_df: pd.DataFrame, ratios_df: pd.DataFrame
) -> pd.DataFrame:
    """Merge standardized panel data with computed ratios and construct clean regressors."""
    if panel_df.empty or ratios_df.empty:
        return pd.DataFrame()

    ratio_cols = [
        c
        for c in (
            "ticker",
            "calendar_quarter",
            "revenue_yoy_pct",
            "gross_margin_pct",
            "operating_margin_pct",
            "net_margin_pct",
            "fcf_margin_pct",
            "capex_intensity_pct",
            "roa_pct",
            "roic_pct",
        )
        if c in ratios_df.columns
    ]
    df = panel_df.merge(ratios_df[ratio_cols], on=["ticker", "calendar_quarter"], how="left")
    df["tech_dummy"] = (df["sector"] == "Technology").astype(float)
    df["log_assets"] = np.log(df["total_assets"].where(df["total_assets"] > 0, np.nan))
    df["q_period"] = df["calendar_quarter"].apply(_quarter_to_period_index)
    df["q_timestamp"] = df["q_period"].dt.to_timestamp()

    # Construct interaction terms (Technology vs Consumer Staples differential sensitivity)
    for macro_col in (
        "cpiaucsl_yoy_pct",
        "ppiaco_yoy_pct",
        "pce_yoy_pct",
        "gdpc1_yoy_pct",
        "fedfunds_level",
        "dgs10_level",
        "dtwexbgs_yoy_pct",
    ):
        if macro_col in df.columns:
            df[f"tech_x_{macro_col}"] = df["tech_dummy"] * df[macro_col]

    # Winsorize extreme 1% tails of growth/margin ratios to prevent single-quarter restructuring distortions
    for dep_col in ("revenue_yoy_pct", "operating_margin_pct", "gross_margin_pct", "capex_intensity_pct"):
        if dep_col in df.columns and df[dep_col].notna().sum() > 20:
            lo, hi = df[dep_col].quantile([0.01, 0.99])
            df[f"{dep_col}_w"] = df[dep_col].clip(lower=lo, upper=hi)

    return df.sort_values(["ticker", "q_timestamp"]).reset_index(drop=True)


def _extract_lm_params(res: Any, spec_name: str, estimator: str, dep_var: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for var in res.params.index:
        rows.append(
            {
                "specification": spec_name,
                "estimator": estimator,
                "dependent_var": dep_var,
                "variable": str(var),
                "coef": round(float(res.params[var]), 6),
                "std_err": round(float(res.std_errors[var]), 6),
                "t_stat": round(float(res.tstats[var]), 4),
                "p_value": round(float(res.pvalues[var]), 6),
                "r2_overall": round(float(getattr(res, "rsquared_overall", res.rsquared)), 4),
                "r2_within": round(float(getattr(res, "rsquared_within", np.nan)), 4) if hasattr(res, "rsquared_within") else np.nan,
                "n_obs": int(res.nobs),
                "n_entities": int(res.entity_info.total) if hasattr(res, "entity_info") else np.nan,
            }
        )
    return rows


def _hausman_test(fe_res: Any, re_res: Any, spec_name: str) -> dict[str, Any]:
    """Compute Hausman test comparing Entity Fixed Effects vs Random Effects."""
    common = [v for v in fe_res.params.index if v in re_res.params.index and v.lower() not in {"const", "intercept"}]
    if not common:
        return {}
    b_fe = fe_res.params[common].values
    b_re = re_res.params[common].values
    v_fe = fe_res.cov.loc[common, common].values
    v_re = re_res.cov.loc[common, common].values
    diff_b = b_fe - b_re
    diff_v = v_fe - v_re
    try:
        inv_v = np.linalg.pinv(diff_v)
        stat = float(diff_b.T @ inv_v @ diff_b)
        stat = max(0.0, stat)
        df_h = len(common)
        p_val = float(1.0 - stats.chi2.cdf(stat, df=df_h))
        rec = "Entity Fixed Effects preferred (reject RE consistency)" if p_val < 0.05 else "Random Effects consistent (fail to reject H0)"
    except Exception:
        stat, df_h, p_val, rec = np.nan, len(common), np.nan, "Inconclusive"
    return {
        "specification": spec_name,
        "chi2_stat": round(stat, 4) if pd.notna(stat) else np.nan,
        "df": df_h,
        "p_value": round(p_val, 6) if pd.notna(p_val) else np.nan,
        "preferred_model": rec,
    }


def run_econometric_suite(
    panel_df: pd.DataFrame, ratios_df: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """
    Estimate all 5 macro-financial hypotheses across Pooled OLS, Entity FE, RE, and Two-Way FE,
    plus Hausman tests, VIFs, residual diagnostics, and stationarity tests.
    """
    df = prepare_econometric_panel(panel_df, ratios_df)
    if df.empty:
        return {
            "panel_coefficients": pd.DataFrame(),
            "hausman_tests": pd.DataFrame(),
            "vif_results": pd.DataFrame(),
            "diagnostics": pd.DataFrame(),
            "stationarity_tests": pd.DataFrame(),
        }

    # Five core empirical specifications aligned with Section 4
    specs: list[dict[str, Any]] = [
        {
            "name": "H1: Inflation & Profit Margins",
            "dep": "operating_margin_pct_w",
            "exog": [
                "cpiaucsl_yoy_pct",
                "ppiaco_yoy_pct",
                "fedfunds_level",
                "unrate_level",
                "tech_dummy",
                "tech_x_cpiaucsl_yoy_pct",
                "log_assets",
            ],
            "twfe_exog": ["tech_x_cpiaucsl_yoy_pct", "log_assets"],
        },
        {
            "name": "H2: Consumer Spending & Revenue Growth",
            "dep": "revenue_yoy_pct_w",
            "exog": [
                "pce_yoy_pct",
                "gdpc1_yoy_pct",
                "cpiaucsl_yoy_pct",
                "unrate_level",
                "tech_dummy",
                "tech_x_pce_yoy_pct",
                "log_assets",
            ],
            "twfe_exog": ["tech_x_pce_yoy_pct", "log_assets"],
        },
        {
            "name": "H3: Interest Rates & CapEx Intensity",
            "dep": "capex_intensity_pct_w",
            "exog": [
                "fedfunds_level",
                "dgs10_level",
                "gdpc1_yoy_pct",
                "operating_margin_pct_w",
                "tech_dummy",
                "tech_x_fedfunds_level",
                "log_assets",
            ],
            "twfe_exog": ["operating_margin_pct_w", "tech_x_fedfunds_level", "log_assets"],
        },
        {
            "name": "H4: Exchange Rates & Corporate Revenue",
            "dep": "revenue_yoy_pct_w",
            "exog": [
                "dtwexbgs_yoy_pct",
                "gdpc1_yoy_pct",
                "pce_yoy_pct",
                "tech_dummy",
                "tech_x_dtwexbgs_yoy_pct",
                "log_assets",
            ],
            "twfe_exog": ["tech_x_dtwexbgs_yoy_pct", "log_assets"],
        },
        {
            "name": "H5: Integrated Macro & Sector Interaction (Operating Margin)",
            "dep": "operating_margin_pct_w",
            "exog": [
                "cpiaucsl_yoy_pct",
                "pce_yoy_pct",
                "fedfunds_level",
                "dtwexbgs_yoy_pct",
                "tech_dummy",
                "tech_x_cpiaucsl_yoy_pct",
                "tech_x_fedfunds_level",
                "log_assets",
            ],
            "twfe_exog": ["tech_x_cpiaucsl_yoy_pct", "tech_x_fedfunds_level", "log_assets"],
        },
    ]

    coef_rows: list[dict[str, Any]] = []
    hausman_rows: list[dict[str, Any]] = []
    vif_rows: list[dict[str, Any]] = []
    diag_rows: list[dict[str, Any]] = []

    for spec in specs:
        needed = [spec["dep"]] + spec["exog"]
        sub = df[["ticker", "q_timestamp"] + [c for c in needed if c in df.columns]].dropna().copy()
        if len(sub) < 30 or sub["ticker"].nunique() < 2:
            continue

        panel = sub.set_index(["ticker", "q_timestamp"])
        y = panel[spec["dep"]]

        # Pooled OLS & Random Effects include time-invariant tech_dummy
        X_re = sm.add_constant(panel[spec["exog"]], has_constant="add")
        pooled_res = PooledOLS(y, X_re).fit(cov_type="clustered", cluster_entity=True)
        coef_rows.extend(_extract_lm_params(pooled_res, spec["name"], "Pooled OLS (Clustered SE)", spec["dep"]))

        re_res = RandomEffects(y, X_re).fit(cov_type="robust")
        coef_rows.extend(_extract_lm_params(re_res, spec["name"], "Random Effects (Robust SE)", spec["dep"]))

        # Entity Fixed Effects drops time-invariant tech_dummy to avoid exact collinearity
        fe_cols = [c for c in spec["exog"] if c != "tech_dummy"]
        X_fe = panel[fe_cols]
        fe_res = PanelOLS(y, X_fe, entity_effects=True, drop_absorbed=True).fit(
            cov_type="clustered", cluster_entity=True
        )
        coef_rows.extend(_extract_lm_params(fe_res, spec["name"], "Entity Fixed Effects (Clustered SE)", spec["dep"]))

        # Hausman Test (Entity FE vs RE using unadjusted homoskedastic covariance per Hausman 1978)
        fe_unadj = PanelOLS(y, X_fe, entity_effects=True, drop_absorbed=True).fit(cov_type="unadjusted")
        re_unadj = RandomEffects(y, X_re).fit(cov_type="unadjusted")
        h_res = _hausman_test(fe_unadj, re_unadj, spec["name"])
        if h_res:
            hausman_rows.append(h_res)

        # Two-Way Fixed Effects (Entity + Time FE) using firm-varying interaction terms
        tw_cols = [c for c in spec["twfe_exog"] if c in panel.columns]
        if tw_cols:
            tw_res = PanelOLS(y, panel[tw_cols], entity_effects=True, time_effects=True, drop_absorbed=True).fit(
                cov_type="clustered", cluster_entity=True
            )
            coef_rows.extend(_extract_lm_params(tw_res, spec["name"], "Two-Way Fixed Effects (Entity+Time)", spec["dep"]))

        # VIF & Residual Diagnostics on the OLS specification
        vif_df = compute_vif(sub[spec["exog"]])
        if not vif_df.empty:
            vif_df["specification"] = spec["name"]
            vif_rows.extend(vif_df.to_dict("records"))

        diags = run_residual_diagnostics(
            y=sub[spec["dep"]],
            X=sub[spec["exog"]],
            entity_col=sub["ticker"],
            time_col=sub["q_timestamp"],
            model_label=spec["name"],
        )
        diag_rows.extend(diags)

    # Stationarity tests on macro & cross-sectional mean corporate series
    macro_unique = (
        df.drop_duplicates(subset=["q_timestamp"])
        .sort_values("q_timestamp")
        .set_index("q_timestamp")
    )
    corp_means = df.groupby("q_timestamp")[["revenue_yoy_pct", "operating_margin_pct", "capex_intensity_pct"]].mean()
    stat_inputs = {}
    for col in (
        "cpiaucsl_yoy_pct",
        "ppiaco_yoy_pct",
        "fedfunds_level",
        "gdpc1_yoy_pct",
        "pce_yoy_pct",
        "unrate_level",
        "dgs10_level",
        "dtwexbgs_yoy_pct",
    ):
        if col in macro_unique.columns:
            stat_inputs[col] = macro_unique[col]
    for col in corp_means.columns:
        stat_inputs[f"panel_mean_{col}"] = corp_means[col]
    stationarity_df = run_stationarity_tests(stat_inputs)

    return {
        "panel_coefficients": pd.DataFrame(coef_rows),
        "hausman_tests": pd.DataFrame(hausman_rows),
        "vif_results": pd.DataFrame(vif_rows),
        "diagnostics": pd.DataFrame(diag_rows),
        "stationarity_tests": stationarity_df,
    }
