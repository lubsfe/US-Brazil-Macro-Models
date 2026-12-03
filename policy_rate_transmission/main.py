from __future__ import annotations

try:
    from policy_rate_transmission.config import DEFAULT_START_DATE, PROJECT_DIR
    from policy_rate_transmission.data_ingestion import build_aligned_policy_panel
    from policy_rate_transmission.econometrics import run_full_econometric_suite
    from policy_rate_transmission.visualization import export_policy_artifacts
except ImportError:
    from config import DEFAULT_START_DATE, PROJECT_DIR
    from data_ingestion import build_aligned_policy_panel
    from econometrics import run_full_econometric_suite
    from visualization import export_policy_artifacts


def main() -> None:
    """Executes the end-to-end US-Brazil policy rate transmission pipeline."""
    print("=== STEP 1: LIVE CENTRAL BANK API INGESTION ===")
    panel = build_aligned_policy_panel(start_date=DEFAULT_START_DATE)
    print(
        f"Aligned monthly panel: {len(panel)} months "
        f"({panel.index.min().strftime('%Y-%m-%d')} to {panel.index.max().strftime('%Y-%m-%d')})"
    )

    print("\n=== STEP 2: STATIONARITY, HAC REGRESSIONS & LEAD-LAG DIAGNOSTICS ===")
    results = run_full_econometric_suite(panel)

    print("\n--- ADF Stationarity Tests ---")
    print(results["adf_table"].to_string(index=False))

    m_lvl = results["level_model"]
    print(
        f"\n--- Model 1: Level Co-Movement (R2 = {m_lvl.rsquared:.4f}, "
        f"F = {m_lvl.fvalue:.3f}, p = {m_lvl.f_pvalue:.4f}) ---"
    )
    print(results["level_table"].to_string(index=False))

    m_diff = results["diff_model"]
    print(
        f"\n--- Model 2: Dynamic First-Difference Transmission (R2 = {m_diff.rsquared:.4f}, "
        f"F = {m_diff.fvalue:.3f}, p = {m_diff.f_pvalue:.4f}) ---"
    )
    print(results["diff_table"].to_string(index=False))

    print("\n--- Lead-Lag Cross-Correlations ---")
    print(results["lead_lag_table"].to_string(index=False))

    print("\n=== STEP 3: EXPORTING DATASET & DIAGNOSTIC CHART ===")
    export_policy_artifacts(results, output_dir=PROJECT_DIR)


if __name__ == "__main__":
    main()