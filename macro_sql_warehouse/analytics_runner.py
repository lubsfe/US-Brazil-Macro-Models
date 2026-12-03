"""
analytics_runner.py
Parses and executes standalone analytical SQL queries from analytical_queries.sql,
prints console summaries, exports CSV tables, and renders a multi-panel dashboard.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    from macro_sql_warehouse.config import (
        DB_PATH,
        INDICATORS,
        OUTPUT_DIR,
        QUERIES_PATH,
    )
    from macro_sql_warehouse.warehouse_loader import (
        get_connection,
        initialize_schema,
        seed_dimensions,
        upsert_observations,
    )
except ImportError:
    from config import (
        DB_PATH,
        INDICATORS,
        OUTPUT_DIR,
        QUERIES_PATH,
    )
    from warehouse_loader import (
        get_connection,
        initialize_schema,
        seed_dimensions,
        upsert_observations,
    )


def parse_sql_queries(queries_path: Path = QUERIES_PATH) -> dict[str, str]:
    """Parses '-- QUERY: <name>' blocks from analytical_queries.sql."""
    raw_sql = queries_path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*QUERY:\s*(\w+)\s*\n(.*?)(?=\n--\s*QUERY:|\Z)", flags=re.S)
    matches = pattern.findall(raw_sql)
    if not matches:
        raise ValueError(f"No '-- QUERY: <name>' blocks found in {queries_path}")
    return {name.strip(): sql.strip() for name, sql in matches}


def execute_analytical_suite(
        conn: sqlite3.Connection,
        queries_path: Path = QUERIES_PATH,
) -> dict[str, pd.DataFrame]:
    """Executes all named SQL queries in analytical_queries.sql against SQLite."""
    query_map = parse_sql_queries(queries_path=queries_path)
    results: dict[str, pd.DataFrame] = {}
    for name, sql in query_map.items():
        results[name] = pd.read_sql_query(sql, conn)
    return results


def print_query_summaries(results: dict[str, pd.DataFrame], tail_rows: int = 6) -> None:
    """Prints row counts and recent/key rows for each executed analytical query."""
    for name, df in results.items():
        print(f"\n--- {name} ({len(df)} rows) ---")
        if df.empty:
            print("(No rows returned)")
            continue
        if name == "q5_warehouse_data_quality_audit":
            print(df.to_string(index=False))
        else:
            print(df.tail(tail_rows).to_string(index=False))


def export_query_csvs(
        results: dict[str, pd.DataFrame],
        output_dir: Path = OUTPUT_DIR,
) -> list[Path]:
    """Writes each analytical SQL query output to its own CSV file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    exported_paths: list[Path] = []
    for name, df in results.items():
        csv_path = output_dir / f"{name}.csv"
        df.to_csv(csv_path, index=False)
        exported_paths.append(csv_path)
    return exported_paths


def render_warehouse_dashboard(
        results: dict[str, pd.DataFrame],
        output_dir: Path = OUTPUT_DIR,
) -> Path:
    """Renders a 3-panel 300-DPI diagnostic figure from the SQL analytical outputs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    chart_path = output_dir / "us_brazil_macro_warehouse_dashboard.png"

    q1 = results["q1_ex_post_real_rates_and_carry"].copy()
    q2 = results["q2_fx_returns_rolling_volatility_vix_regimes"].copy()
    q3 = results["q3_labor_market_phillips_divergence"].copy()
    q4 = results["q4_annual_structural_inequality_growth_panel"].copy()

    q1["dt"] = pd.to_datetime(q1["year_month"] + "-01")
    q2["dt"] = pd.to_datetime(q2["year_month"] + "-01")
    q3["dt"] = pd.to_datetime(q3["year_month"] + "-01")

    fig = plt.figure(figsize=(13, 10.5), dpi=300)
    gs = gridspec.GridSpec(3, 2, height_ratios=[1.15, 1.05, 1.0], hspace=0.40, wspace=0.25)

    # Panel 1 (Top, full width): Ex-Post Real Policy Rates & Real Carry Spread
    ax1 = fig.add_subplot(gs[0, :])
    ax1.plot(
        q1["dt"],
        q1["br_ex_post_real_rate"],
        color="#1E8449",
        linewidth=2.0,
        label="Brazil Ex-Post Real Selic (%)",
    )
    ax1.plot(
        q1["dt"],
        q1["us_ex_post_real_rate"],
        color="#1B4F72",
        linewidth=1.9,
        label="US Ex-Post Real Fed Funds (%)",
    )
    ax1.plot(
        q1["dt"],
        q1["real_carry_12m_ma"],
        color="#D95F02",
        linestyle="--",
        linewidth=1.6,
        label="Real Carry Spread 12M MA (pp)",
    )
    ax1.axhline(0, color="#555555", linestyle=":", linewidth=0.9)
    ax1.set_title(
        "Cross-Border Monetary Stance: Ex-Post Real Policy Rates & 12-Month Real Carry Spread",
        fontsize=11,
        fontweight="bold",
        pad=8,
    )
    ax1.set_ylabel("Percent / Percentage Points", fontweight="bold")
    ax1.xaxis.set_major_locator(mdates.YearLocator(2))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.grid(True, linestyle=":", alpha=0.5)
    ax1.legend(loc="upper right", frameon=True, fontsize=9)

    # Panel 2 (Middle, full width): USD/BRL Spot Rate & Rolling 12M Return Variance
    ax2 = fig.add_subplot(gs[1, :])
    ax2_twin = ax2.twinx()

    l1 = ax2.plot(
        q2["dt"],
        q2["usd_brl_spot"],
        color="#1F4E78",
        linewidth=2.0,
        label="Spot USD/BRL (Left Axis)",
    )
    l2 = ax2_twin.fill_between(
        q2["dt"],
        0,
        q2["rolling_12m_ret_variance"].fillna(0),
        color="#7570B3",
        alpha=0.22,
        label="Rolling 12M FX Return Variance (Right Axis)",
    )
    ax2.set_title(
        "USD/BRL Spot Exchange Rate & Rolling 12-Month Return Variance",
        fontsize=11,
        fontweight="bold",
        pad=8,
    )
    ax2.set_ylabel("BRL per USD", fontweight="bold", color="#1F4E78")
    ax2_twin.set_ylabel("Monthly Return Variance (%²)", fontweight="bold", color="#5E4FA2")
    ax2.xaxis.set_major_locator(mdates.YearLocator(2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.grid(True, linestyle=":", alpha=0.5)

    handles = [l1[0], l2]
    labels = [h.get_label() for h in handles]
    ax2.legend(handles, labels, loc="upper left", frameon=True, fontsize=9)

    # Panel 3A (Bottom Left): Monthly Unemployment Rate Comparison (US vs. Brazil)
    ax3 = fig.add_subplot(gs[2, 0])
    ax3.plot(
        q3["dt"],
        q3["br_unemp_pct"],
        color="#1E8449",
        linewidth=1.9,
        label="Brazil (PNAD Contínua)",
    )
    ax3.plot(
        q3["dt"],
        q3["us_unemp_pct"],
        color="#1B4F72",
        linewidth=1.9,
        label="United States (BLS)",
    )
    ax3.set_title("Unemployment Rate Trajectory (%)", fontsize=10.5, fontweight="bold")
    ax3.set_ylabel("Percent of Labor Force", fontsize=9, fontweight="bold")
    ax3.xaxis.set_major_locator(mdates.YearLocator(2))
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax3.grid(True, linestyle=":", alpha=0.5)
    ax3.legend(loc="upper right", frameon=True, fontsize=8.5)

    # Panel 3B (Bottom Right): Annual Structural Gini Inequality Index (World Bank WDI)
    ax4 = fig.add_subplot(gs[2, 1])
    gini_df = q4.dropna(subset=["gini_index"])
    for iso3, label, color in [
        ("BRA", "Brazil Gini (WDI)", "#1E8449"),
        ("USA", "United States Gini (WDI)", "#1B4F72"),
    ]:
        sub = gini_df[gini_df["country_iso3"] == iso3]
        ax4.plot(
            sub["obs_year"],
            sub["gini_index"],
            marker="o",
            markersize=4,
            linewidth=1.9,
            color=color,
            label=label,
        )
    ax4.set_title("Structural Income Inequality (Gini Index)", fontsize=10.5, fontweight="bold")
    ax4.set_ylabel("Gini Index (0–100)", fontsize=9, fontweight="bold")
    ax4.grid(True, linestyle=":", alpha=0.5)
    ax4.legend(loc="center right", frameon=True, fontsize=8.5)

    plt.savefig(chart_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return chart_path


def run_analytics_pipeline(
        db_path: Path | str = DB_PATH,
        queries_path: Path = QUERIES_PATH,
        output_dir: Path = OUTPUT_DIR,
) -> dict[str, pd.DataFrame]:
    """Opens the SQLite warehouse, runs all analytical queries, and exports CSV/PNG deliverables."""
    conn = get_connection(db_path=db_path)
    try:
        results = execute_analytical_suite(conn, queries_path=queries_path)
        print_query_summaries(results)
        csv_files = export_query_csvs(results, output_dir=output_dir)
        chart_file = render_warehouse_dashboard(results, output_dir=output_dir)
        print(f"\nExported {len(csv_files)} CSV files to: {output_dir}")
        print(f"Rendered dashboard chart to: {chart_file.name}")
        return results
    finally:
        conn.close()


def _build_synthetic_verification_db() -> sqlite3.Connection:
    """Creates an in-memory SQLite database populated across all 16 indicators for smoke testing."""
    conn = get_connection(":memory:")
    initialize_schema(conn)
    seed_dimensions(conn)

    rng = np.random.default_rng(42)
    monthly_dates = pd.date_range("2015-01-31", "2025-12-31", freq="ME")
    annual_dates = pd.date_range("2015-12-31", "2025-12-31", freq="YE")

    synthetic_frames: list[pd.DataFrame] = []
    for meta in INDICATORS:
        dates = annual_dates if meta.frequency == "A" else monthly_dates
        n = len(dates)
        if "GINI" in meta.indicator_key:
            vals = np.linspace(51.5, 48.8, n) if meta.country_iso3 == "BRA" else np.linspace(41.0, 41.5, n)
        elif "GDP_GROWTH" in meta.indicator_key:
            vals = rng.normal(2.2, 1.5, n)
        elif "LFPR" in meta.indicator_key:
            vals = np.linspace(61.5, 62.5, n)
        elif "CPI_INDEX" in meta.indicator_key:
            vals = 237.0 * np.cumprod(1.0 + rng.normal(0.0025, 0.001, n))
        elif "IPCA_MOM" in meta.indicator_key:
            vals = rng.normal(0.45, 0.25, n)
        elif "SELIC" in meta.indicator_key:
            vals = np.linspace(12.5, 11.25, n)
        elif "FED_FUNDS" in meta.indicator_key:
            vals = np.linspace(0.25, 4.50, n)
        elif "USD_BRL" in meta.indicator_key or "PTAX" in meta.indicator_key:
            vals = np.linspace(3.10, 5.45, n) + rng.normal(0, 0.12, n)
        elif "VIX" in meta.indicator_key:
            vals = rng.uniform(13.0, 32.0, n)
        elif "COMMODITIES" in meta.indicator_key:
            vals = np.linspace(100.0, 165.0, n)
        else:
            vals = np.linspace(8.5, 6.2, n) if meta.country_iso3 == "BRA" else np.linspace(5.5, 4.1, n)

        synthetic_frames.append(
            pd.DataFrame(
                {
                    "indicator_key": meta.indicator_key,
                    "obs_date": dates.strftime("%Y-%m-%d"),
                    "obs_year": dates.year,
                    "obs_month": dates.month,
                    "obs_quarter": dates.quarter,
                    "raw_value": np.round(vals, 4),
                }
            )
        )

    upsert_observations(conn, pd.concat(synthetic_frames, ignore_index=True))
    conn.commit()
    return conn


if __name__ == "__main__":
    print("=== STEP 6 SMOKE TEST: ANALYTICAL QUERY RUNNER & REPORTING ===")
    if DB_PATH.exists():
        print(f"Running analytical suite against live database: {DB_PATH}")
        run_analytics_pipeline(db_path=DB_PATH)
    else:
        print("macro_warehouse.db not built yet; running verification against synthetic in-memory DB...")
        test_conn = _build_synthetic_verification_db()
        try:
            test_results = execute_analytical_suite(test_conn)
            print_query_summaries(test_results, tail_rows=3)
            exported_csvs = export_query_csvs(test_results, output_dir=OUTPUT_DIR)
            exported_png = render_warehouse_dashboard(test_results, output_dir=OUTPUT_DIR)
            print(f"\nVerified {len(exported_csvs)} CSV exports and chart: {exported_png.name}")
        finally:
            test_conn.close()