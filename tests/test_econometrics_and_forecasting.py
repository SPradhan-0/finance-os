"""Tests for econometric models, diagnostic tests, and zero-leakage forecasting."""

from __future__ import annotations

from src.config import DB_PATH
from src.storage.db import read_table


def test_econometric_models_and_diagnostics_populated() -> None:
    coefs = read_table("econometric_coefficients", DB_PATH)
    hausman = read_table("econometric_hausman_tests", DB_PATH)
    vif = read_table("econometric_vif", DB_PATH)
    diag = read_table("econometric_diagnostics", DB_PATH)
    stat = read_table("econometric_stationarity", DB_PATH)

    assert not coefs.empty
    estimators = set(coefs["estimator"].unique())
    assert "Pooled OLS (Clustered SE)" in estimators
    assert "Entity Fixed Effects (Clustered SE)" in estimators
    assert "Random Effects (Robust SE)" in estimators
    assert "Two-Way Fixed Effects (Entity+Time)" in estimators

    assert len(hausman) == 5
    assert not vif.empty
    assert not diag.empty
    assert not stat.empty


def test_forecasting_leaderboard_and_intervals() -> None:
    eval_df = read_table("forecast_evaluations", DB_PATH)
    fc_df = read_table("forecast_series", DB_PATH)

    assert len(eval_df) == 6 * 3 * 5  # 6 tickers x 3 targets x 5 models
    assert (eval_df["rmse"] >= eval_df["mae"] - 1e-6).all()

    fwd = fc_df[fc_df["record_type"] == "forward_forecast"]
    assert not fwd.empty
    assert (fwd["is_simulated"] == 1).all()
    assert (fwd["pi95_high"] >= fwd["pi80_high"]).all()
    assert (fwd["pi95_low"] <= fwd["pi80_low"]).all()
