from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller

try:
    from policy_rate_transmission.config import (
        DEFAULT_START_DATE,
        MAX_LAG_MONTHS,
        ROLLING_WINDOW_MONTHS,
    )
    from policy_rate_transmission.data_ingestion import build_aligned_policy_panel
except ImportError:
    from config import (
        DEFAULT_START_DATE,
        MAX_LAG_MONTHS,
        ROLLING_WINDOW_MONTHS,
    )
    from data_ingestion import build_aligned_policy_panel


def run_adf_stationarity_tests(panel: pd.DataFrame) -> pd.DataFrame:
    """Runs Augmented Dickey-Fuller tests on policy rate levels vs. monthly first differences."""
    specs = [
        ("fed_funds_rate", "Level (% p.a.)"),
        ("delta_fed_funds", "First Difference (pp/mo)"),
        ("selic_rate", "Level (% p.a.)"),
        ("delta_selic", "First Difference (pp/mo)"),
        ("rate_spread", "Level (pp)"),
        ("delta_spread", "First Difference (pp/mo)"),
    ]

    rows: list[dict] = []
    for col, form_label in specs:
        series = panel[col].dropna()
        adf_stat, p_val, used_lag, _, _, _ = adfuller(
            series, autolag="AIC", result_object=False
        )
        rows.append(
            {
                "variable": col,
                "form": form_label,
                "adf_stat": round(float(adf_stat), 4),
                "p_value": round(float(p_val), 4),
                "lags": int(used_lag),
                "stationary_5pct": "Yes" if p_val < 0.05 else "No (Persistent)",
            }
        )
    return pd.DataFrame(rows)


def _fit_hac_ols(
        df: pd.DataFrame,
        target_col: str,
        feature_cols: list[str],
        hac_lags: int = 4,
) -> tuple[sm.regression.linear_model.RegressionResultsWrapper, pd.DataFrame]:
    """Fits OLS with Newey-West HAC covariance and returns the fitted model and tidy summary."""
    clean_df = df[[target_col, *feature_cols]].dropna().copy()
    y = clean_df[target_col]
    X = sm.add_constant(clean_df[feature_cols])

    model = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})

    summary_rows: list[dict] = []
    for term in model.params.index:
        summary_rows.append(
            {
                "term": term,
                "coef": round(float(model.params[term]), 4),
                "hac_se": round(float(model.bse[term]), 4),
                "t_stat": round(float(model.tvalues[term]), 3),
                "p_value": round(float(model.pvalues[term]), 4),
            }
        )
    return model, pd.DataFrame(summary_rows)


def estimate_hac_transmission_models(
        panel: pd.DataFrame,
        hac_lags: int = 4,
) -> dict[str, object]:
    """Estimates level pass-through and stationary dynamic rate transmission regressions."""
    # Model 1: Level regression (Selic_t = a + b * FedFunds_t + e_t)
    level_model, level_table = _fit_hac_ols(
        df=panel,
        target_col="selic_rate",
        feature_cols=["fed_funds_rate"],
        hac_lags=hac_lags,
    )

    # Model 2: Stationary dynamic specification in monthly changes
    dyn_df = panel.copy()
    dyn_df["delta_fed_funds_lag1"] = dyn_df["delta_fed_funds"].shift(1)
    dyn_df["delta_selic_lag1"] = dyn_df["delta_selic"].shift(1)

    diff_model, diff_table = _fit_hac_ols(
        df=dyn_df,
        target_col="delta_selic",
        feature_cols=["delta_fed_funds", "delta_fed_funds_lag1", "delta_selic_lag1"],
        hac_lags=hac_lags,
    )

    return {
        "level_model": level_model,
        "level_table": level_table,
        "diff_model": diff_model,
        "diff_table": diff_table,
    }


def compute_lead_lag_correlations(
        panel: pd.DataFrame,
        max_lag: int = MAX_LAG_MONTHS,
) -> pd.DataFrame:
    """Computes Corr(delta_FedFunds_t, delta_Selic_{t+k}) across k in [-max_lag, +max_lag]."""
    fed_chg = panel["delta_fed_funds"]
    selic_chg = panel["delta_selic"]

    rows: list[dict] = []
    for k in range(-max_lag, max_lag + 1):
        # shift(-k) aligns delta_Selic_{t+k} with delta_FedFunds_t
        aligned = pd.concat(
            [fed_chg.rename("fed"), selic_chg.shift(-k).rename("selic")],
            axis=1,
        ).dropna()

        n_obs = len(aligned)
        r_val = float(aligned["fed"].corr(aligned["selic"]))
        if n_obs > 2 and abs(r_val) < 1.0:
            t_stat = r_val * np.sqrt((n_obs - 2) / (1.0 - r_val**2))
            p_val = float(2.0 * stats.t.sf(abs(t_stat), df=n_obs - 2))
        else:
            t_stat = np.nan
            p_val = np.nan

        if k < 0:
            timing = f"Selic leads Fed by {abs(k)}m"
        elif k > 0:
            timing = f"Fed leads Selic by {k}m"
        else:
            timing = "Contemporaneous (0m)"

        rows.append(
            {
                "lag_months": k,
                "timing": timing,
                "n_obs": n_obs,
                "pearson_r": round(r_val, 4),
                "t_stat": round(float(t_stat), 3),
                "p_value": round(float(p_val), 4),
                "significant_5pct": "Yes" if p_val < 0.05 else "No",
            }
        )

    return pd.DataFrame(rows)


def compute_rolling_diagnostics(
        panel: pd.DataFrame,
        window: int = ROLLING_WINDOW_MONTHS,
) -> pd.DataFrame:
    """Computes rolling pass-through slope (levels) and rolling correlation (rate changes)."""
    enriched = panel.copy()

    rolling_cov = enriched["selic_rate"].rolling(window).cov(enriched["fed_funds_rate"])
    rolling_var = enriched["fed_funds_rate"].rolling(window).var()
    enriched["rolling_level_beta"] = rolling_cov / rolling_var

    enriched["rolling_diff_corr"] = (
        enriched["delta_selic"]
        .rolling(window)
        .corr(enriched["delta_fed_funds"])
    )
    return enriched


def run_full_econometric_suite(panel: pd.DataFrame) -> dict[str, object]:
    """Executes all stationarity, HAC regression, lead-lag, and rolling regime diagnostics."""
    adf_table = run_adf_stationarity_tests(panel)
    hac_results = estimate_hac_transmission_models(panel, hac_lags=4)
    lead_lag_table = compute_lead_lag_correlations(panel, max_lag=MAX_LAG_MONTHS)
    enriched_panel = compute_rolling_diagnostics(panel, window=ROLLING_WINDOW_MONTHS)

    return {
        "adf_table": adf_table,
        "lead_lag_table": lead_lag_table,
        "enriched_panel": enriched_panel,
        **hac_results,
    }


if __name__ == "__main__":
    print("=== STEP 3 SMOKE TEST: POLICY RATE TRANSMISSION ECONOMETRICS ===")
    raw_panel = build_aligned_policy_panel(start_date=DEFAULT_START_DATE)
    results = run_full_econometric_suite(raw_panel)

    print("\n--- 1. AUGMENTED DICKEY-FULLER (ADF) STATIONARITY TESTS ---")
    print(results["adf_table"].to_string(index=False))

    m_lvl = results["level_model"]
    print(
        f"\n--- 2. MODEL 1: LEVEL RATE CO-MOVEMENT (Selic_t ~ FedFunds_t, Newey-West HAC) ---\n"
        f"N = {int(m_lvl.nobs)} | R2 = {m_lvl.rsquared:.4f} | "
        f"Adj R2 = {m_lvl.rsquared_adj:.4f} | F-stat = {m_lvl.fvalue:.3f} (p = {m_lvl.f_pvalue:.4f})"
    )
    print(results["level_table"].to_string(index=False))

    m_diff = results["diff_model"]
    print(
        f"\n--- 3. MODEL 2: DYNAMIC FIRST-DIFFERENCE TRANSMISSION (Delta_Selic_t, Newey-West HAC) ---\n"
        f"N = {int(m_diff.nobs)} | R2 = {m_diff.rsquared:.4f} | "
        f"Adj R2 = {m_diff.rsquared_adj:.4f} | F-stat = {m_diff.fvalue:.3f} (p = {m_diff.f_pvalue:.4f})"
    )
    print(results["diff_table"].to_string(index=False))

    print("\n--- 4. LEAD-LAG CROSS-CORRELATIONS: Corr(Delta_FedFunds_t, Delta_Selic_{t+k}) ---")
    print(results["lead_lag_table"].to_string(index=False))