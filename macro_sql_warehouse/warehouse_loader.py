"""
warehouse_loader.py
Idempotent SQLite data warehouse loader handling schema initialization,
dimension seeding, fact observation upserts, and ETL audit logging.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

try:
    from macro_sql_warehouse.config import (
        COUNTRIES,
        DB_PATH,
        INDICATORS,
        SCHEMA_PATH,
        SOURCES,
    )
    from macro_sql_warehouse.extractors import (
        FACT_COLUMNS,
        SourceExtractionResult,
        extract_all_indicators,
    )
except ImportError:
    from config import (
        COUNTRIES,
        DB_PATH,
        INDICATORS,
        SCHEMA_PATH,
        SOURCES,
    )
    from extractors import (
        FACT_COLUMNS,
        SourceExtractionResult,
        extract_all_indicators,
    )


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Opens a SQLite connection with foreign-key enforcement enabled."""
    if isinstance(db_path, Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        target = str(db_path)
    else:
        target = db_path

    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    if target != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def initialize_schema(
        conn: sqlite3.Connection,
        schema_path: Path = SCHEMA_PATH,
) -> None:
    """Executes schema.sql DDL statements to initialize tables, indexes, and views."""
    ddl_script = schema_path.read_text(encoding="utf-8")
    conn.executescript(ddl_script)
    conn.execute("PRAGMA foreign_keys = ON;")


def seed_dimensions(conn: sqlite3.Connection) -> dict[str, int]:
    """Idempotently upserts countries, sources, and indicators into dimension tables."""
    country_sql = """
                  INSERT INTO dim_countries (
                      country_iso3, country_iso2, country_name, region,
                      currency_code, central_bank, statistics_agency
                  )
                  VALUES (?, ?, ?, ?, ?, ?, ?)
                      ON CONFLICT(country_iso3) DO UPDATE SET
                      country_iso2      = excluded.country_iso2,
                                                       country_name      = excluded.country_name,
                                                       region            = excluded.region,
                                                       currency_code     = excluded.currency_code,
                                                       central_bank      = excluded.central_bank,
                                                       statistics_agency = excluded.statistics_agency; \
                  """
    conn.executemany(
        country_sql,
        [
            (
                c.country_iso3,
                c.country_iso2,
                c.country_name,
                c.region,
                c.currency_code,
                c.central_bank,
                c.statistics_agency,
            )
            for c in COUNTRIES
        ],
    )

    source_sql = """
                 INSERT INTO dim_sources (
                     source_id, source_name, base_url, country_scope
                 )
                 VALUES (?, ?, ?, ?)
                     ON CONFLICT(source_id) DO UPDATE SET
                     source_name   = excluded.source_name,
                                                   base_url      = excluded.base_url,
                                                   country_scope = excluded.country_scope; \
                 """
    conn.executemany(
        source_sql,
        [
            (s.source_id, s.source_name, s.base_url, s.country_scope)
            for s in SOURCES
        ],
    )

    indicator_sql = """
                    INSERT INTO dim_indicators (
                        indicator_key, source_id, native_series_id, country_iso3,
                        indicator_name, category, frequency, unit, transformation_note
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(indicator_key) DO UPDATE SET
                        source_id           = excluded.source_id,
                                                          native_series_id    = excluded.native_series_id,
                                                          country_iso3        = excluded.country_iso3,
                                                          indicator_name      = excluded.indicator_name,
                                                          category            = excluded.category,
                                                          frequency           = excluded.frequency,
                                                          unit                = excluded.unit,
                                                          transformation_note = excluded.transformation_note; \
                    """
    conn.executemany(
        indicator_sql,
        [
            (
                i.indicator_key,
                i.source_id,
                i.native_series_id,
                i.country_iso3,
                i.indicator_name,
                i.category,
                i.frequency,
                i.unit,
                i.transformation_note,
            )
            for i in INDICATORS
        ],
    )

    return {
        "dim_countries": len(COUNTRIES),
        "dim_sources": len(SOURCES),
        "dim_indicators": len(INDICATORS),
    }


def upsert_observations(conn: sqlite3.Connection, df: pd.DataFrame) -> int:
    """Idempotently upserts fact rows into fact_macro_observations."""
    if df.empty:
        return 0

    clean = df[FACT_COLUMNS].copy()
    records = list(
        zip(
            clean["indicator_key"].astype(str),
            clean["obs_date"].astype(str),
            clean["obs_year"].astype(int),
            clean["obs_month"].astype(int),
            clean["obs_quarter"].astype(int),
            clean["raw_value"].astype(float),
        )
    )

    upsert_sql = """
                 INSERT INTO fact_macro_observations (
                     indicator_key, obs_date, obs_year, obs_month, obs_quarter, raw_value
                 )
                 VALUES (?, ?, ?, ?, ?, ?)
                     ON CONFLICT(indicator_key, obs_date) DO UPDATE SET
                     obs_year    = excluded.obs_year,
                                                                 obs_month   = excluded.obs_month,
                                                                 obs_quarter = excluded.obs_quarter,
                                                                 raw_value   = excluded.raw_value,
                                                                 ingested_at = datetime('now'); \
                 """
    conn.executemany(upsert_sql, records)
    return len(records)


def log_etl_run(
        conn: sqlite3.Connection,
        result: SourceExtractionResult,
        rows_upserted: int,
) -> None:
    """Appends an execution audit record to etl_pipeline_runs."""
    conn.execute(
        """
        INSERT INTO etl_pipeline_runs (
            source_id, series_count, rows_upserted, status, notes
        )
        VALUES (?, ?, ?, ?, ?);
        """,
        (
            result.source_id,
            result.series_attempted,
            rows_upserted,
            result.status,
            result.notes,
        ),
    )


def get_warehouse_inventory(conn: sqlite3.Connection) -> pd.DataFrame:
    """Returns a coverage table summarizing row counts and date ranges per indicator."""
    query = """
            SELECT
                i.indicator_key,
                i.source_id,
                i.country_iso3,
                i.frequency,
                COUNT(f.obs_id) AS row_count,
                MIN(f.obs_date) AS min_date,
                MAX(f.obs_date) AS max_date
            FROM dim_indicators AS i
                     LEFT JOIN fact_macro_observations AS f
                               ON i.indicator_key = f.indicator_key
            GROUP BY
                i.indicator_key,
                i.source_id,
                i.country_iso3,
                i.frequency
            ORDER BY
                i.source_id,
                i.country_iso3,
                i.indicator_key; \
            """
    return pd.read_sql_query(query, conn)


def load_extraction_results(
        results: dict[str, SourceExtractionResult],
        db_path: Path | str = DB_PATH,
        schema_path: Path = SCHEMA_PATH,
) -> pd.DataFrame:
    """Initializes schema, seeds dimensions, upserts all extracted facts, and logs ETL runs."""
    conn = get_connection(db_path=db_path)
    try:
        initialize_schema(conn, schema_path=schema_path)
        seed_dimensions(conn)

        for source_id, result in results.items():
            rows_upserted = upsert_observations(conn, result.observations)
            log_etl_run(conn, result, rows_upserted=rows_upserted)
            print(
                f"  [SQLite] Loaded {source_id:<7} | status={result.status:<7} "
                f"| rows_upserted={rows_upserted}"
            )

        conn.commit()
        return get_warehouse_inventory(conn)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    # Smoke-test warehouse loading & idempotency in an in-memory SQLite database
    sample_keys = {"US_FED_FUNDS", "BR_SELIC_TARGET", "BR_GINI_WDI"}
    sample_metas = tuple(m for m in INDICATORS if m.indicator_key in sample_keys)

    print("=== STEP 4 SMOKE TEST: IDEMPOTENT SQLITE WAREHOUSE LOADER ===")
    sample_results = extract_all_indicators(indicators=sample_metas)

    conn = get_connection(":memory:")
    initialize_schema(conn)
    dim_counts = seed_dimensions(conn)

    # Load twice to verify ON CONFLICT idempotency does not duplicate rows
    for pass_num in (1, 2):
        for res in sample_results.values():
            upserted = upsert_observations(conn, res.observations)
            if pass_num == 1:
                log_etl_run(conn, res, rows_upserted=upserted)
        conn.commit()

    inventory = get_warehouse_inventory(conn)
    loaded_only = inventory[inventory["row_count"] > 0]
    audit_df = pd.read_sql_query("SELECT * FROM etl_pipeline_runs;", conn)
    view_count = conn.execute("SELECT COUNT(*) FROM vw_macro_observations_enriched;").fetchone()[0]
    conn.close()

    print(f"\nDimension rows seeded : {dim_counts}")
    print(f"Enriched view rows    : {view_count} (matches single-pass sum: {loaded_only['row_count'].sum()})")
    print("\n--- WAREHOUSE INVENTORY (LOADED TEST SERIES) ---")
    print(loaded_only.to_string(index=False))
    print("\n--- ETL AUDIT LOG ---")
    print(audit_df[["run_id", "source_id", "series_count", "rows_upserted", "status"]].to_string(index=False))