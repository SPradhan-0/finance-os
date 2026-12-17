"""Quantitative forecasting with rolling-origin validation, zero leakage, and intervals."""

from __future__ import annotations

from typing import Any
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from src.analytics.fpa import _next_quarter


def _compute_metrics(actual: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    err = actual - pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    bias = float(np.mean(err))
    # Compute MAPE only where actual values are materially non-zero
    if np.all(np.abs(actual) > 1e-3):
        mape = float(np.mean(np.abs(err / actual)) * 100.0)
    else:
        mape = np.nan
    return {"mae": mae, "rmse": rmse, "mape": mape, "bias": bias}


def _forecast_baseline_hist_growth(train: pd.Series) -> float:
    """Seasonal YoY growth baseline using strictly prior observations."""
    if len(train) >= 8:
        yoy_rates = (train.iloc[4:].values / np.where(np.abs(train.iloc[:-4].values) > 1e-6, train.iloc[:-4].values, np.nan)) - 1.0
        valid = yoy_rates[np.isfinite(yoy_rates)]
        g = float(np.clip(np.median(valid[-4:]), -0.25, 0.35)) if len(valid) > 0 else 0.0
        return float(train.iloc[-4]) * (1.0 + g)
    return float(train.iloc[-1])


def _forecast_holt_winters(train: pd.Series) -> float:
    if len(train) >= 12 and np.all(train > 0):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = ExponentialSmoothing(
                    train.values, trend="add", seasonal="add", seasonal_periods=4
                ).fit(optimized=True)
                return float(model.forecast(1)[0])
        except Exception:
            pass
    if len(train) >= 6:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = ExponentialSmoothing(train.values, trend="add").fit(optimized=True)
                return float(model.forecast(1)[0])
        except Exception:
            pass
    return float(train.iloc[-1])


def _forecast_sarima(train: pd.Series) -> float:
    if len(train) >= 16:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                mod = SARIMAX(
                    train.values,
                    order=(1, 1, 0),
                    seasonal_order=(0, 1, 0, 4),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                ).fit(disp=False)
                return float(mod.forecast(1)[0])
        except Exception:
            pass
    return float(train.iloc[-1])


def _build_lag_features(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """Strictly lagged feature matrix (zero data leakage) for Regression & ML models."""
    feat = pd.DataFrame(index=df.index)
    feat["lag1"] = df[target_col].shift(1)
    feat["lag2"] = df[target_col].shift(2)
    feat["lag4"] = df[target_col].shift(4)
    feat["rolling4_mean"] = df[target_col].shift(1).rolling(4).mean()
    q_num = df["calendar_quarter"].str[-1].astype(int)
    feat["q2"] = (q_num == 2).astype(float)
    feat["q3"] = (q_num == 3).astype(float)
    feat["q4"] = (q_num == 4).astype(float)
    if "pce_yoy_pct" in df.columns:
        feat["pce_yoy_lag1"] = df["pce_yoy_pct"].shift(1)
    if "cpiaucsl_yoy_pct" in df.columns:
        feat["cpi_yoy_lag1"] = df["cpiaucsl_yoy_pct"].shift(1)
    return feat


def _forecast_regression_or_ml(
    df: pd.DataFrame, target_col: str, train_end_idx: int, use_rf: bool = False
) -> float:
    feat = _build_lag_features(df, target_col)
    train_mask = feat.iloc[:train_end_idx].notna().all(axis=1) & df[target_col].iloc[:train_end_idx].notna()
    if train_mask.sum() < 12 or feat.iloc[train_end_idx].isna().any():
        return float(df[target_col].iloc[train_end_idx - 1])

    X_train = feat.iloc[:train_end_idx][train_mask].values
    y_train = df[target_col].iloc[:train_end_idx][train_mask].values
    X_test = feat.iloc[[train_end_idx]].values

    if use_rf:
        model = RandomForestRegressor(n_estimators=100, max_depth=4, random_state=42)
    else:
        model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(X_train, y_train)
    return float(model.predict(X_test)[0])


def run_quantitative_forecasting(
    panel_df: pd.DataFrame,
    ratios_df: pd.DataFrame,
    eval_horizon: int = 8,
    forward_horizon: int = 4,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Execute rolling-origin out-of-sample evaluation (zero leakage) and forward forecasting
    with prediction intervals for revenue, total_operating_costs, and free_cash_flow.
    """
    if panel_df.empty or ratios_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    merged = panel_df.merge(
        ratios_df[["ticker", "calendar_quarter", "free_cash_flow"]],
        on=["ticker", "calendar_quarter"],
        how="left",
    )
    # Canonical total operating costs = revenue - operating_income (GAAP exact across all firms)
    merged["total_operating_costs"] = np.where(
        merged["revenue"].notna() & merged["operating_income"].notna(),
        merged["revenue"] - merged["operating_income"],
        np.nan,
    )

    eval_rows: list[dict[str, Any]] = []
    forecast_rows: list[dict[str, Any]] = []
    targets = ("revenue", "total_operating_costs", "free_cash_flow")
    model_names = (
        "Historical_Growth_Baseline",
        "Ridge_Macro_Regression",
        "Holt_Winters_ETS",
        "SARIMA",
        "Random_Forest_ML",
    )

    for ticker, grp in merged.groupby("ticker", sort=False):
        g = grp.sort_values("calendar_quarter").reset_index(drop=True)
        for target in targets:
            sub = g.dropna(subset=[target]).reset_index(drop=True)
            if len(sub) < 24:
                continue

            start_test = len(sub) - eval_horizon
            preds_by_model: dict[str, list[float]] = {m: [] for m in model_names}
            actuals: list[float] = []
            test_quarters: list[str] = []

            for t_idx in range(start_test, len(sub)):
                train_s = sub[target].iloc[:t_idx]
                actuals.append(float(sub[target].iloc[t_idx]))
                test_quarters.append(str(sub["calendar_quarter"].iloc[t_idx]))

                preds_by_model["Historical_Growth_Baseline"].append(_forecast_baseline_hist_growth(train_s))
                preds_by_model["Ridge_Macro_Regression"].append(_forecast_regression_or_ml(sub, target, t_idx, use_rf=False))
                preds_by_model["Holt_Winters_ETS"].append(_forecast_holt_winters(train_s))
                preds_by_model["SARIMA"].append(_forecast_sarima(train_s))
                preds_by_model["Random_Forest_ML"].append(_forecast_regression_or_ml(sub, target, t_idx, use_rf=True))

            act_arr = np.array(actuals, dtype=float)
            best_model = None
            best_rmse = np.inf
            best_resid_std = float(np.std(act_arr)) * 0.1

            for m_name in model_names:
                p_arr = np.array(preds_by_model[m_name], dtype=float)
                metrics = _compute_metrics(act_arr, p_arr)
                eval_rows.append(
                    {
                        "ticker": ticker,
                        "target_metric": target,
                        "model_name": m_name,
                        "eval_quarters": len(act_arr),
                        "mae": round(metrics["mae"], 2),
                        "rmse": round(metrics["rmse"], 2),
                        "mape_pct": round(metrics["mape"], 2) if pd.notna(metrics["mape"]) else np.nan,
                        "forecast_bias": round(metrics["bias"], 2),
                        "is_best_model": 0,
                    }
                )
                if metrics["rmse"] < best_rmse:
                    best_rmse = metrics["rmse"]
                    best_model = m_name
                    best_resid_std = float(np.std(act_arr - p_arr, ddof=1)) if len(act_arr) > 1 else metrics["rmse"]

                # Record backtest predictions for plotting
                for q_str, act_v, pred_v in zip(test_quarters, act_arr, p_arr):
                    forecast_rows.append(
                        {
                            "ticker": ticker,
                            "target_metric": target,
                            "model_name": m_name,
                            "calendar_quarter": q_str,
                            "record_type": "backtest",
                            "is_simulated": 0,
                            "actual_value": round(float(act_v), 2),
                            "predicted_value": round(float(pred_v), 2),
                            "pi80_low": np.nan,
                            "pi80_high": np.nan,
                            "pi95_low": np.nan,
                            "pi95_high": np.nan,
                        }
                    )

            # Flag best model in eval_rows
            for r in reversed(eval_rows):
                if r["ticker"] == ticker and r["target_metric"] == target and r["model_name"] == best_model:
                    r["is_best_model"] = 1
                    break

            # Iterative 4-quarter forward forecast for each model using full history
            last_q = str(sub["calendar_quarter"].iloc[-1])
            for m_name in model_names:
                work_df = sub.copy()
                # Compute this model's empirical residual std for intervals
                m_preds = np.array(preds_by_model[m_name], dtype=float)
                m_std = float(np.std(act_arr - m_preds, ddof=1)) if len(act_arr) > 1 else float(np.mean(np.abs(act_arr - m_preds)))
                m_std = max(m_std, 1.0)

                for h in range(1, forward_horizon + 1):
                    next_q = _next_quarter(last_q, h)
                    # Append dummy row for lagged feature evaluation
                    new_row = work_df.iloc[-1].copy()
                    new_row["calendar_quarter"] = next_q
                    new_row[target] = np.nan
                    work_df = pd.concat([work_df, pd.DataFrame([new_row])], ignore_index=True)
                    idx_next = len(work_df) - 1
                    train_s = work_df[target].iloc[:idx_next]

                    if m_name == "Historical_Growth_Baseline":
                        yhat = _forecast_baseline_hist_growth(train_s)
                    elif m_name == "Holt_Winters_ETS":
                        yhat = _forecast_holt_winters(train_s)
                    elif m_name == "SARIMA":
                        yhat = _forecast_sarima(train_s)
                    elif m_name == "Ridge_Macro_Regression":
                        yhat = _forecast_regression_or_ml(work_df, target, idx_next, use_rf=False)
                    else:
                        yhat = _forecast_regression_or_ml(work_df, target, idx_next, use_rf=True)

                    work_df.loc[idx_next, target] = yhat
                    scale = np.sqrt(h)
                    forecast_rows.append(
                        {
                            "ticker": ticker,
                            "target_metric": target,
                            "model_name": m_name,
                            "calendar_quarter": next_q,
                            "record_type": "forward_forecast",
                            "is_simulated": 1,
                            "actual_value": np.nan,
                            "predicted_value": round(float(yhat), 2),
                            "pi80_low": round(float(yhat - 1.2816 * m_std * scale), 2),
                            "pi80_high": round(float(yhat + 1.2816 * m_std * scale), 2),
                            "pi95_low": round(float(yhat - 1.9600 * m_std * scale), 2),
                            "pi95_high": round(float(yhat + 1.9600 * m_std * scale), 2),
                        }
                    )

    return pd.DataFrame(eval_rows), pd.DataFrame(forecast_rows)
