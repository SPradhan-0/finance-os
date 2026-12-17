"""Monte Carlo simulations (2,000 iterations) and stress tests with disclosed assumptions."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


def simulate_company_paths(
    ttm_revenue: float,
    mean_rev_growth_pct: float,
    std_rev_growth_pct: float,
    mean_op_margin_pct: float,
    std_op_margin_pct: float,
    mean_capex_int_pct: float,
    ocf_to_opinc_ratio: float = 1.10,
    corr_growth_margin: float = 0.25,
    n_sims: int = 2000,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Simulate 1-year forward Revenue, Operating Income, and FCF using correlated Normal shocks.

    Distributional assumptions:
    - Annual revenue growth ~ Normal(mean_rev_growth_pct, std_rev_growth_pct)
    - Operating margin ~ Normal(mean_op_margin_pct, std_op_margin_pct), correlated via Cholesky
    - CapEx intensity ~ Normal(mean_capex_int_pct, max(0.5, 0.15 * mean_capex_int_pct)), floored at 0.2%
    """
    rng = np.random.default_rng(seed)
    cov_corr = np.array([[1.0, corr_growth_margin], [corr_growth_margin, 1.0]])
    L = np.linalg.cholesky(cov_corr)
    z = rng.standard_normal((n_sims, 2)) @ L.T

    g_sim = (mean_rev_growth_pct + std_rev_growth_pct * z[:, 0]) / 100.0
    g_sim = np.clip(g_sim, -0.50, 0.80)
    om_sim = (mean_op_margin_pct + std_op_margin_pct * z[:, 1]) / 100.0
    om_sim = np.clip(om_sim, -0.30, 0.70)

    capex_std = max(0.3, 0.15 * mean_capex_int_pct)
    capex_sim = np.clip(
        rng.normal(mean_capex_int_pct, capex_std, size=n_sims), 0.2, 40.0
    ) / 100.0

    sim_rev = ttm_revenue * (1.0 + g_sim)
    sim_opinc = sim_rev * om_sim
    sim_ocf = sim_opinc * ocf_to_opinc_ratio
    sim_capex = sim_rev * capex_sim
    sim_fcf = sim_ocf - sim_capex

    return pd.DataFrame(
        {
            "sim_id": np.arange(1, n_sims + 1),
            "sim_rev_growth_pct": g_sim * 100.0,
            "sim_op_margin_pct": om_sim * 100.0,
            "sim_revenue": sim_rev,
            "sim_operating_income": sim_opinc,
            "sim_free_cash_flow": sim_fcf,
        }
    )


def run_monte_carlo_suite(
    ratios_df: pd.DataFrame, n_sims: int = 2000, seed: int = 42
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run baseline Monte Carlo (2,000 sims) and macro stress tests for all companies."""
    if ratios_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    summary_rows: list[dict[str, Any]] = []
    stress_rows: list[dict[str, Any]] = []

    stress_scenarios = {
        "Baseline Stochastic": {"g_shift": 0.0, "om_shift": 0.0, "capex_shift": 0.0},
        "Stagflation Margin Squeeze": {"g_shift": -3.0, "om_shift": -4.0, "capex_shift": 0.5},
        "Demand Recession Shock": {"g_shift": -8.0, "om_shift": -3.0, "capex_shift": -0.5},
        "Rate & CapEx Spike": {"g_shift": -1.5, "om_shift": -1.5, "capex_shift": 2.5},
    }

    for idx, (ticker, grp) in enumerate(ratios_df.groupby("ticker", sort=False)):
        g = grp.sort_values("calendar_quarter").reset_index(drop=True)
        hist = g.tail(24)
        ttm = g.tail(4)
        ttm_rev = float(ttm["revenue"].sum())
        ttm_opinc = float(ttm["operating_income"].sum())
        ttm_ocf = float(ttm["operating_cash_flow"].sum())
        ocf_ratio = float(np.clip(ttm_ocf / ttm_opinc, 0.70, 1.80)) if ttm_opinc > 0 else 1.10

        rev_g_s = hist["revenue_yoy_pct"].dropna()
        op_m_s = hist["operating_margin_pct"].dropna()
        capex_s = hist["capex_intensity_pct"].dropna()

        mu_g = float(np.clip(rev_g_s.mean(), -5.0, 25.0)) if not rev_g_s.empty else 5.0
        sd_g = float(np.clip(rev_g_s.std(ddof=1), 2.0, 15.0)) if len(rev_g_s) > 2 else 5.0
        mu_om = float(op_m_s.mean()) if not op_m_s.empty else 20.0
        sd_om = float(np.clip(op_m_s.std(ddof=1), 1.0, 10.0)) if len(op_m_s) > 2 else 3.0
        mu_capex = float(capex_s.mean()) if not capex_s.empty else 4.0

        common_gm = hist[["revenue_yoy_pct", "operating_margin_pct"]].dropna()
        corr_gm = float(np.clip(common_gm.corr().iloc[0, 1], -0.7, 0.7)) if len(common_gm) > 5 else 0.25
        if np.isnan(corr_gm):
            corr_gm = 0.25

        for sc_name, shifts in stress_scenarios.items():
            paths = simulate_company_paths(
                ttm_revenue=ttm_rev,
                mean_rev_growth_pct=mu_g + shifts["g_shift"],
                std_rev_growth_pct=sd_g,
                mean_op_margin_pct=mu_om + shifts["om_shift"],
                std_op_margin_pct=sd_om,
                mean_capex_int_pct=max(0.5, mu_capex + shifts["capex_shift"]),
                ocf_to_opinc_ratio=ocf_ratio,
                corr_growth_margin=corr_gm,
                n_sims=n_sims,
                seed=seed + idx,
            )

            for metric_col, metric_label in (
                ("sim_revenue", "Revenue"),
                ("sim_operating_income", "Operating Income"),
                ("sim_free_cash_flow", "Free Cash Flow"),
            ):
                vals = paths[metric_col].values
                rec = {
                    "ticker": ticker,
                    "scenario": sc_name,
                    "metric": metric_label,
                    "n_simulations": n_sims,
                    "is_simulated": 1,
                    "assumption_mean_growth_pct": round(mu_g + shifts["g_shift"], 2),
                    "assumption_std_growth_pct": round(sd_g, 2),
                    "assumption_mean_op_margin_pct": round(mu_om + shifts["om_shift"], 2),
                    "assumption_std_op_margin_pct": round(sd_om, 2),
                    "assumption_corr_g_om": round(corr_gm, 3),
                    "mean": round(float(np.mean(vals)), 2),
                    "std": round(float(np.std(vals, ddof=1)), 2),
                    "p05": round(float(np.percentile(vals, 5)), 2),
                    "p25": round(float(np.percentile(vals, 25)), 2),
                    "p50": round(float(np.percentile(vals, 50)), 2),
                    "p75": round(float(np.percentile(vals, 75)), 2),
                    "p95": round(float(np.percentile(vals, 95)), 2),
                    "prob_negative_pct": round(float(np.mean(vals < 0) * 100.0), 2),
                }
                if sc_name == "Baseline Stochastic":
                    summary_rows.append(rec)
                stress_rows.append(rec)

    return pd.DataFrame(summary_rows), pd.DataFrame(stress_rows)
