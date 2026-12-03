# Cross-Border US–Brazil Macroeconomic SQL Data Warehouse & ETL Pipeline

A relational **SQLite** data warehouse and modular **Python** ETL pipeline integrating live macroeconomic, financial market, and structural inequality time series across the **United States** and **Brazil** from **FRED**, **Banco Central do Brasil (BCB SGS)**, and the **World Bank World Development Indicators (WDI)**.

![US-Brazil Macroeconomic Warehouse Dashboard](./outputs/us_brazil_macro_warehouse_dashboard.png)

---

## 1. Motivation & Engineering Design

Empirical macroeconomic research across countries requires reconciling heterogeneous API schemas, mixed reporting frequencies (daily policy rates and spot FX, monthly inflation and labor surveys, annual structural inequality indices), and periodic historical data revisions. Rather than relying on ad-hoc flat CSV merges, this module implements a normalized relational warehouse backed by idempotent Python ETL ingestion and standalone analytical SQL:

* **Normalized Hybrid Star / 3NF Schema (`schema.sql`):** Separates reference metadata (`dim_countries`, `dim_sources`, `dim_indicators`) from time-series observations (`fact_macro_observations`) and pipeline execution telemetry (`etl_pipeline_runs`), enforced with `PRAGMA foreign_keys = ON`, `UNIQUE` composite keys, and time-series indexes.
* **Semantic Analytical Views (`schema.sql`):** Pre-computes cross-table joins (`vw_macro_observations_enriched`), deduplicated month-end snapshots (`vw_monthly_latest_observations` using `ROW_NUMBER() OVER`) that harmonize daily and monthly series without inducing monthly-averaging autocorrelation, and annual cross-country panels (`vw_annual_country_panel`).
* **Idempotent Upserts (`warehouse_loader.py`):** Uses SQLite `ON CONFLICT(indicator_key, obs_date) DO UPDATE` so re-running the pipeline refreshes revised official macro releases without duplicating historical rows.
* **Resilient Multi-API Ingestion (`extractors.py`):** Handles FRED direct CSV streams, 8-year window chunking for BCB SGS daily endpoints (respecting BCB's 10-year server cap), and World Bank WDI v2 JSON pagination with exponential retry backoff.

---

## 2. Warehouse Data Model & Indicator Coverage

### Relational Schema
| Object | Type | Grain / Role |
| :--- | :--- | :--- |
| `dim_countries` | Dimension Table | Country ISO codes (`USA`, `BRA`), currency (`USD`, `BRL`), central bank, and statistical agency |
| `dim_sources` | Dimension Table | Official API providers (`FRED`, `BCB_SGS`, `WB_WDI`) and base endpoint URLs |
| `dim_indicators` | Dimension Table | 16 registered indicators with native series IDs, economic categories, frequencies (`D`, `M`, `A`), and units |
| `fact_macro_observations` | Fact Table | Unified `(indicator_key, obs_date)` observation store with calendar partition columns (`obs_year`, `obs_month`, `obs_quarter`) |
| `etl_pipeline_runs` | Audit Table | Per-source run timestamps, series counts, upserted row counts, and execution status (`SUCCESS`, `PARTIAL`, `FAILED`) |
| `vw_monthly_latest_observations` | Analytical View | Month-end closing snapshot per indicator via `ROW_NUMBER() OVER (PARTITION BY indicator_key, year_month ORDER BY obs_date DESC)` |
| `vw_annual_country_panel` | Analytical View | Annual country-indicator panel bridging annual WDI series with annualized high-frequency macro series |

### Registered Indicators (16 Live Series | 26,195 Observations)
* **Monetary Policy:** US Effective Federal Funds Rate (`FRED:DFF`), Brazil Selic Target Rate (`BCB_SGS:432`).
* **Inflation:** US CPI All Urban Consumers (`FRED:CPIAUCSL`), Brazil IPCA Monthly % Variation (`BCB_SGS:433`).
* **Exchange Rates & External Risk:** Spot USD/BRL (`FRED:DEXBZUS`), Brazil PTAX Closing Sell Rate (`BCB_SGS:1`), CBOE VIX Index (`FRED:VIXCLS`), IMF Global All Commodities Index (`FRED:PALLFNFINDEXM`).
* **Labor Markets:** US Civilian Unemployment Rate (`FRED:UNRATE`), Brazil PNAD Contínua Unemployment Rate (`BCB_SGS:24369`), US & Brazil Labor Force Participation Rates (`WB_WDI:SL.TLF.CACT.ZS`).
* **Structural Growth & Inequality:** US & Brazil Real GDP Growth (`WB_WDI:NY.GDP.MKTP.KD.ZG`), US & Brazil Gini Inequality Index (`WB_WDI:SI.POV.GINI`).

---

## 3. Analytical SQL Queries & Empirical Highlights (`analytical_queries.sql`)

All economic transformations and cross-country comparisons are written in pure SQLite SQL using Common Table Expressions (CTEs) and window functions (`LAG`, `AVG() OVER`, `MAX() OVER`, `RANK() OVER`, `NTILE`, `FIRST_VALUE`):

1. **`q1_ex_post_real_rates_and_carry` (188 months):** Computes 12-month US CPI inflation via `LAG(..., 12)` and geometrically compounds Brazil's trailing 12-month IPCA via rolling `LAG(..., 1..11)` windows. As of September 2026, Brazil's `13.75%` Selic rate against `4.58%` YoY IPCA generated a `+9.17%` ex-post real policy rate versus `+0.16%` in the US (`3.88%` Fed Funds vs. `3.72%` CPI YoY), maintaining a `+9.01 pp` real carry spread (`9.62 pp` 12-month moving average).
2. **`q2_fx_returns_rolling_volatility_vix_regimes` (202 months):** Measures monthly USD/BRL percentage returns, rolling 12-month return variance, distance from 12-month spot highs (`MAX() OVER`), and global volatility regimes (`NTILE(4)` on month-end VIX closes). In November 2026, spot USD/BRL rose `+10.31%` MoM to `5.9847` as the VIX entered `Q4: Global Stress` (`21.96`), lifting rolling 12-month FX return variance from `7.38` to `15.14`.
3. **`q3_labor_market_phillips_divergence` (175 months):** Aligns US and Brazilian monthly unemployment trajectories, 12-month unemployment shifts (`LAG(..., 12)`), cross-country unemployment gaps, and historical peak unemployment rankings (`RANK() OVER`). By October 2026, Brazilian unemployment reached its lowest reading in the PNAD Contínua sample (`5.1%`, ranked `175` of `175`), compressing the Brazil–US unemployment gap (`5.1%` vs. `4.1%`) to `+1.0 pp`.
4. **`q4_annual_structural_inequality_growth_panel` (34 country-years):** Joins annual World Bank Gini, GDP growth, and labor participation series with annualized policy rates and USD/BRL averages, tracking cumulative Gini shifts via `FIRST_VALUE() OVER`. Brazil's Gini index narrowed `-2.6` points from 2011 to `50.3` in 2024 while the US Gini widened `+1.6` points from 2010 to `41.8`, alongside 2024–2025 real GDP growth of `3.42%` and `2.29%` in Brazil versus `2.79%` and `2.16%` in the US.
5. **`q5_warehouse_data_quality_audit` (16 series):** Audits row counts, earliest/latest observation dates, and latest ETL ingestion statuses across all registered indicators.

---

## 4. Modular Repository Architecture

```text
macro_sql_warehouse/
├── __init__.py                   # Package initializer
├── schema.sql                    # SQLite DDL: tables, foreign keys, indexes, and analytical views
├── config.py                     # Repository paths, sample bounds, and typed dimension/indicator registries
├── extractors.py                 # Live FRED, BCB SGS (8-year chunked), and World Bank WDI API extractors
├── warehouse_loader.py           # Idempotent SQLite schema builder, dimension seeder, fact upserter, and ETL logger
├── analytical_queries.sql        # 5 standalone SQL queries using CTEs and window functions
├── analytics_runner.py           # SQL query runner, console summary printer, CSV exporter, and chart renderer
├── main.py                       # Top-level end-to-end pipeline orchestrator
├── macro_warehouse.db            # Self-contained populated SQLite warehouse (26,195 observations)
├── outputs/                      # Exported query CSVs (q1–q5) and 3-panel PNG dashboard
└── README.md                     # Warehouse architecture and analytical documentation