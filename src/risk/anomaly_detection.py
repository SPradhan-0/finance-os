"""Statistical anomaly detection (Z-score & Isolation Forest) — strictly non-fraud outlier flags."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


MONITORED_METRICS = (
    "revenue_yoy_pct",
    "operating_margin_pct",
    "net_margin_pct",
    "fcf_margin_pct",
    "capex_intensity_pct",
    "accruals_ratio",
)


def detect_statistical_anomalies(
    ratios_df: pd.DataFrame,
    z_threshold: float = 2.5,
    contamination: float = 0.08,
) -> pd.DataFrame:
    """
    Detect statistical outliers per company using robust Z-scores and Isolation Forest.

    IMPORTANT: All flagged observations are labeled strictly as 'Statistical Outlier (Non-Fraud)'
    and never imply accounting misconduct or fraud.
    """
    if ratios_df.empty:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    avail_cols = [c for c in MONITORED_METRICS if c in ratios_df.columns]

    for ticker, grp in ratios_df.groupby("ticker", sort=False):
        g = grp.sort_values("calendar_quarter").reset_index(drop=True).copy()
        company_name = str(g["company_name"].iloc[0])
        sector = str(g["sector"].iloc[0])

        # Compute per-company Z-scores across monitored KPIs
        z_df = pd.DataFrame(index=g.index)
        for col in avail_cols:
            s = g[col]
            sd = s.std(ddof=1)
            if pd.notna(sd) and sd > 1e-9:
                z_df[col] = (s - s.mean()) / sd
            else:
                z_df[col] = 0.0

        # Isolation Forest on complete rows across core metrics
        iso_cols = [c for c in ("revenue_yoy_pct", "operating_margin_pct", "net_margin_pct", "fcf_margin_pct") if c in g.columns]
        iso_flags = np.zeros(len(g), dtype=bool)
        iso_scores = np.zeros(len(g), dtype=float)
        valid_mask = g[iso_cols].notna().all(axis=1) if iso_cols else pd.Series(False, index=g.index)

        if valid_mask.sum() >= 16:
            X_scaled = StandardScaler().fit_transform(g.loc[valid_mask, iso_cols].values)
            iso = IsolationForest(
                n_estimators=150, contamination=contamination, random_state=42
            )
            preds = iso.fit_predict(X_scaled)
            scores = iso.decision_function(X_scaled)
            iso_flags[valid_mask.values] = preds == -1
            iso_scores[valid_mask.values] = scores

        for i in range(len(g)):
            z_row = z_df.iloc[i]
            exceeded = [
                f"{col} (z={z_row[col]:+.2f})"
                for col in avail_cols
                if pd.notna(z_row[col]) and abs(z_row[col]) >= z_threshold
            ]
            max_abs_z = float(z_row.abs().max()) if not z_row.empty else 0.0
            is_z_outlier = len(exceeded) > 0
            is_iso_outlier = bool(iso_flags[i])

            if is_z_outlier and is_iso_outlier:
                method = "Both (Z-Score & Isolation Forest)"
            elif is_z_outlier:
                method = "Z-Score Threshold"
            elif is_iso_outlier:
                method = "Isolation Forest"
            else:
                method = "Normal"

            rows.append(
                {
                    "ticker": ticker,
                    "company_name": company_name,
                    "sector": sector,
                    "calendar_quarter": str(g.loc[i, "calendar_quarter"]),
                    "period_end_date": str(g.loc[i, "period_end_date"]),
                    "is_statistical_outlier": int(is_z_outlier or is_iso_outlier),
                    "classification_label": "Statistical Outlier (Non-Fraud)" if (is_z_outlier or is_iso_outlier) else "Within Normal Statistical Range",
                    "detection_method": method,
                    "max_abs_zscore": round(max_abs_z, 3),
                    "isolation_forest_score": round(float(iso_scores[i]), 4),
                    "trigger_drivers": "; ".join(exceeded) if exceeded else ("Multivariate distribution tail" if is_iso_outlier else "None"),
                    "revenue_yoy_pct": round(float(g.loc[i, "revenue_yoy_pct"]), 2) if pd.notna(g.loc[i, "revenue_yoy_pct"]) else np.nan,
                    "operating_margin_pct": round(float(g.loc[i, "operating_margin_pct"]), 2) if pd.notna(g.loc[i, "operating_margin_pct"]) else np.nan,
                    "net_margin_pct": round(float(g.loc[i, "net_margin_pct"]), 2) if pd.notna(g.loc[i, "net_margin_pct"]) else np.nan,
                    "fcf_margin_pct": round(float(g.loc[i, "fcf_margin_pct"]), 2) if pd.notna(g.loc[i, "fcf_margin_pct"]) else np.nan,
                }
            )

    return pd.DataFrame(rows)
