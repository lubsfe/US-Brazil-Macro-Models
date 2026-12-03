"""
main.py
Lightweight top-level orchestrator for the US-Brazil Cross-Border Macroeconomic
SQLite Data Warehouse, ETL Ingestion Pipeline, and SQL Analytics Suite.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

try:
    from macro_sql_warehouse.analytics_runner import run_analytics_pipeline
    from macro_sql_warehouse.config import (
        DB_PATH,
        DEFAULT_END_DATE,
        DEFAULT_START_DATE,
        INDICATORS,
        OUTPUT_DIR,
        QUERIES_PATH,
        SCHEMA_PATH,
    )
    from macro_sql_warehouse.extractors import extract_all_indicators
    from macro_sql_warehouse.warehouse_loader import load_extraction_results
except ImportError:
    from analytics_runner import run_analytics_pipeline
    from config import (
        DB_PATH,
        DEFAULT_END_DATE,
        DEFAULT_START_DATE,
        INDICATORS,
        OUTPUT_DIR,
        QUERIES_PATH,
        SCHEMA_PATH,
    )
    from extractors import extract_all_indicators
    from warehouse_loader import load_extraction_results


def verify_generated_artifacts(
        db_path: Path = DB_PATH,
        output_dir: Path = OUTPUT_DIR,
) -> pd.DataFrame:
    """Confirms that the SQLite warehouse file, CSV exports, and chart exist on disk."""
    expected_paths: list[Path] = [
        db_path,
        output_dir / "q1_ex_post_real_rates_and_carry.csv",
        output_dir / "q2_fx_returns_rolling_volatility_vix_regimes.csv",
        output_dir / "q3_labor_market_phillips_divergence.csv",
        output_dir / "q4_annual_structural_inequality_growth_panel.csv",
        output_dir / "q5_warehouse_data_quality_audit.csv",
        output_dir / "us_brazil_macro_warehouse_dashboard.png",
        ]

    records = []
    for path in expected_paths:
        exists = path.exists()
        size_kb = round(path.stat().st_size / 1024, 1) if exists else 0.0
        records.append(
            {
                "artifact": path.name,
                "exists": exists,
                "size_kb": size_kb,
            }
        )
    return pd.DataFrame(records)


def main() -> None:
    """Executes the full extract -> load -> SQL analytics -> reporting workflow."""
    start_time = time.perf_counter()

    print("==============================================================================")
    print("  US-BRAZIL CROSS-BORDER MACROECONOMIC SQL DATA WAREHOUSE & ETL PIPELINE      ")
    print("==============================================================================")
    print(f"Sample window : {DEFAULT_START_DATE} to {DEFAULT_END_DATE}")
    print(f"Target SQLite : {DB_PATH}")

    print("\n=== STAGE 1: MULTI-SOURCE LIVE API EXTRACTION (FRED, BCB SGS, WORLD BANK) ===")
    extraction_results = extract_all_indicators(
        indicators=INDICATORS,
        start_date=DEFAULT_START_DATE,
        end_date=DEFAULT_END_DATE,
    )

    print("\n=== STAGE 2: IDEMPOTENT SQLITE WAREHOUSE LOADING & ETL AUDIT LOGGING ===")
    inventory_df = load_extraction_results(
        results=extraction_results,
        db_path=DB_PATH,
        schema_path=SCHEMA_PATH,
    )
    print("\n--- WAREHOUSE SERIES COVERAGE INVENTORY ---")
    print(inventory_df.to_string(index=False))

    print("\n=== STAGE 3: EXECUTING STANDALONE ANALYTICAL SQL SUITE & EXPORTING REPORTS ===")
    run_analytics_pipeline(
        db_path=DB_PATH,
        queries_path=QUERIES_PATH,
        output_dir=OUTPUT_DIR,
    )

    elapsed = time.perf_counter() - start_time
    artifact_df = verify_generated_artifacts(db_path=DB_PATH, output_dir=OUTPUT_DIR)

    print("\n==============================================================================")
    print(f"  PIPELINE COMPLETE IN {elapsed:.2f} SECONDS — VERIFIED DELIVERABLES")
    print("==============================================================================")
    print(artifact_df.to_string(index=False))


if __name__ == "__main__":
    main()