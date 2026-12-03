-- ============================================================================
-- schema.sql
-- Cross-Border US-Brazil Macroeconomic SQLite Data Warehouse (3NF / Star Hybrid)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. Dimension Tables
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_countries (
                                             country_iso3       TEXT PRIMARY KEY,
                                             country_iso2       TEXT NOT NULL UNIQUE,
                                             country_name       TEXT NOT NULL,
                                             region             TEXT NOT NULL,
                                             currency_code      TEXT NOT NULL,
                                             central_bank       TEXT NOT NULL,
                                             statistics_agency  TEXT NOT NULL,
                                             created_at         TEXT NOT NULL DEFAULT (datetime('now'))
    );

CREATE TABLE IF NOT EXISTS dim_sources (
                                           source_id          TEXT PRIMARY KEY,
                                           source_name        TEXT NOT NULL,
                                           base_url           TEXT NOT NULL,
                                           country_scope      TEXT NOT NULL,
                                           created_at         TEXT NOT NULL DEFAULT (datetime('now'))
    );

CREATE TABLE IF NOT EXISTS dim_indicators (
                                              indicator_key       TEXT PRIMARY KEY,
                                              source_id           TEXT NOT NULL,
                                              native_series_id    TEXT NOT NULL,
                                              country_iso3        TEXT NOT NULL,
                                              indicator_name      TEXT NOT NULL,
                                              category            TEXT NOT NULL,
                                              frequency           TEXT NOT NULL CHECK (frequency IN ('D', 'M', 'Q', 'A')),
    unit                TEXT NOT NULL,
    transformation_note TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (source_id, native_series_id, country_iso3),
    FOREIGN KEY (source_id) REFERENCES dim_sources (source_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (country_iso3) REFERENCES dim_countries (country_iso3)
    ON UPDATE CASCADE ON DELETE RESTRICT
    );

-- ----------------------------------------------------------------------------
-- 2. Fact & ETL Audit Tables
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_macro_observations (
                                                       obs_id             INTEGER PRIMARY KEY AUTOINCREMENT,
                                                       indicator_key      TEXT NOT NULL,
                                                       obs_date           TEXT NOT NULL,
                                                       obs_year           INTEGER NOT NULL,
                                                       obs_month          INTEGER NOT NULL CHECK (obs_month BETWEEN 1 AND 12),
    obs_quarter        INTEGER NOT NULL CHECK (obs_quarter BETWEEN 1 AND 4),
    raw_value          REAL NOT NULL,
    ingested_at        TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (indicator_key, obs_date),
    FOREIGN KEY (indicator_key) REFERENCES dim_indicators (indicator_key)
    ON UPDATE CASCADE ON DELETE CASCADE
    );

CREATE TABLE IF NOT EXISTS etl_pipeline_runs (
                                                 run_id             INTEGER PRIMARY KEY AUTOINCREMENT,
                                                 run_timestamp      TEXT NOT NULL DEFAULT (datetime('now')),
    source_id          TEXT NOT NULL,
    series_count       INTEGER NOT NULL DEFAULT 0,
    rows_upserted      INTEGER NOT NULL DEFAULT 0,
    status             TEXT NOT NULL CHECK (status IN ('SUCCESS', 'PARTIAL', 'FAILED')),
    notes              TEXT,
    FOREIGN KEY (source_id) REFERENCES dim_sources (source_id)
    ON UPDATE CASCADE ON DELETE RESTRICT
    );

-- ----------------------------------------------------------------------------
-- 3. Performance Indexes for Time-Series Joins & Window Partitioning
-- ----------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_dim_indicators_country_cat
    ON dim_indicators (country_iso3, category);

CREATE INDEX IF NOT EXISTS idx_fact_indicator_date
    ON fact_macro_observations (indicator_key, obs_date);

CREATE INDEX IF NOT EXISTS idx_fact_date
    ON fact_macro_observations (obs_date);

CREATE INDEX IF NOT EXISTS idx_fact_year_indicator
    ON fact_macro_observations (obs_year, indicator_key);

-- ----------------------------------------------------------------------------
-- 4. Semantic Analytical Views
-- ----------------------------------------------------------------------------

-- Enriched observation view joining facts with country, indicator, and source metadata
DROP VIEW IF EXISTS vw_macro_observations_enriched;
CREATE VIEW vw_macro_observations_enriched AS
SELECT
    f.obs_id,
    f.obs_date,
    f.obs_year,
    f.obs_month,
    f.obs_quarter,
    f.indicator_key,
    i.indicator_name,
    i.category,
    i.frequency,
    i.unit,
    c.country_iso3,
    c.country_name,
    c.currency_code,
    s.source_id,
    s.source_name,
    f.raw_value,
    f.ingested_at
FROM fact_macro_observations AS f
         INNER JOIN dim_indicators AS i
                    ON f.indicator_key = i.indicator_key
         INNER JOIN dim_countries AS c
                    ON i.country_iso3 = c.country_iso3
         INNER JOIN dim_sources AS s
                    ON i.source_id = s.source_id;

-- Month-end snapshot view harmonizing Daily ('D') and Monthly ('M') series without averaging bias
DROP VIEW IF EXISTS vw_monthly_latest_observations;
CREATE VIEW vw_monthly_latest_observations AS
WITH ranked_monthly AS (
    SELECT
        f.indicator_key,
        i.indicator_name,
        i.category,
        i.country_iso3,
        c.country_name,
        i.source_id,
        i.frequency,
        i.unit,
        strftime('%Y-%m', f.obs_date) AS year_month,
        f.obs_year,
        f.obs_month,
        f.obs_quarter,
        f.obs_date AS exact_obs_date,
        f.raw_value,
        ROW_NUMBER() OVER (
            PARTITION BY f.indicator_key, strftime('%Y-%m', f.obs_date)
            ORDER BY f.obs_date DESC
        ) AS rn
    FROM fact_macro_observations AS f
             INNER JOIN dim_indicators AS i
                        ON f.indicator_key = i.indicator_key
             INNER JOIN dim_countries AS c
                        ON i.country_iso3 = c.country_iso3
    WHERE i.frequency IN ('D', 'M')
)
SELECT
    indicator_key,
    indicator_name,
    category,
    country_iso3,
    country_name,
    source_id,
    frequency,
    unit,
    year_month,
    obs_year,
    obs_month,
    obs_quarter,
    exact_obs_date,
    raw_value AS month_end_value
FROM ranked_monthly
WHERE rn = 1;

-- Annual cross-country panel aggregating high-frequency series alongside annual WDI series
DROP VIEW IF EXISTS vw_annual_country_panel;
CREATE VIEW vw_annual_country_panel AS
SELECT
    i.country_iso3,
    c.country_name,
    f.obs_year,
    i.category,
    f.indicator_key,
    i.indicator_name,
    i.frequency,
    i.unit,
    ROUND(AVG(f.raw_value), 6) AS annual_avg_value,
    COUNT(f.obs_id) AS obs_count,
    MIN(f.obs_date) AS first_obs_date,
    MAX(f.obs_date) AS last_obs_date
FROM fact_macro_observations AS f
         INNER JOIN dim_indicators AS i
                    ON f.indicator_key = i.indicator_key
         INNER JOIN dim_countries AS c
                    ON i.country_iso3 = c.country_iso3
GROUP BY
    i.country_iso3,
    c.country_name,
    f.obs_year,
    i.category,
    f.indicator_key,
    i.indicator_name,
    i.frequency,
    i.unit;