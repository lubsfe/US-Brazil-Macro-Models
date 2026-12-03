-- ============================================================================
-- analytical_queries.sql
-- Cross-Border US-Brazil Macroeconomic Analytical Queries (SQLite 3.35+)
-- Each query block is delimited by "-- QUERY: <query_name>" for modular execution.
-- ============================================================================

-- QUERY: q1_ex_post_real_rates_and_carry
WITH monthly_base AS (
    SELECT
        year_month,
        obs_year,
        obs_month,
        MAX(CASE WHEN indicator_key = 'US_FED_FUNDS'    THEN month_end_value END) AS us_fed_funds,
        MAX(CASE WHEN indicator_key = 'US_CPI_INDEX'    THEN month_end_value END) AS us_cpi_index,
        MAX(CASE WHEN indicator_key = 'BR_SELIC_TARGET' THEN month_end_value END) AS br_selic_target,
        MAX(CASE WHEN indicator_key = 'BR_IPCA_MOM'     THEN month_end_value END) AS br_ipca_mom
    FROM vw_monthly_latest_observations
    WHERE indicator_key IN ('US_FED_FUNDS', 'US_CPI_INDEX', 'BR_SELIC_TARGET', 'BR_IPCA_MOM')
    GROUP BY year_month, obs_year, obs_month
),
     inflation_derived AS (
         SELECT
             year_month,
             obs_year,
             obs_month,
             us_fed_funds,
             br_selic_target,
             -- 12-month YoY US CPI percentage change
             ((us_cpi_index / NULLIF(LAG(us_cpi_index, 12) OVER (ORDER BY year_month), 0.0)) - 1.0) * 100.0 AS us_cpi_yoy,
             -- Exact 12-month compounded Brazilian IPCA inflation: prod_{k=0..11}(1 + ipca_{t-k}/100) - 1
             (
                 (1.0 + br_ipca_mom / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  1) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  2) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  3) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  4) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  5) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  6) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  7) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  8) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom,  9) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom, 10) OVER (ORDER BY year_month) / 100.0)
                     * (1.0 + LAG(br_ipca_mom, 11) OVER (ORDER BY year_month) / 100.0)
                     - 1.0
                 ) * 100.0 AS br_ipca_yoy
         FROM monthly_base
     ),
     real_rates AS (
         SELECT
             year_month,
             obs_year,
             obs_month,
             ROUND(us_fed_funds, 2) AS us_fed_funds,
             ROUND(us_cpi_yoy, 2)   AS us_cpi_yoy,
             ROUND(us_fed_funds - us_cpi_yoy, 2) AS us_ex_post_real_rate,
             ROUND(br_selic_target, 2) AS br_selic_target,
             ROUND(br_ipca_yoy, 2)     AS br_ipca_yoy,
             ROUND(br_selic_target - br_ipca_yoy, 2) AS br_ex_post_real_rate,
             ROUND(br_selic_target - us_fed_funds, 2) AS nominal_rate_spread_pp,
             ROUND((br_selic_target - br_ipca_yoy) - (us_fed_funds - us_cpi_yoy), 2) AS real_carry_spread_pp
         FROM inflation_derived
         WHERE us_cpi_yoy IS NOT NULL
           AND br_ipca_yoy IS NOT NULL
           AND us_fed_funds IS NOT NULL
           AND br_selic_target IS NOT NULL
     )
SELECT
    year_month,
    us_fed_funds,
    us_cpi_yoy,
    us_ex_post_real_rate,
    br_selic_target,
    br_ipca_yoy,
    br_ex_post_real_rate,
    nominal_rate_spread_pp,
    real_carry_spread_pp,
    ROUND(
            AVG(real_carry_spread_pp) OVER (
            ORDER BY year_month
            ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
        ),
            2
    ) AS real_carry_12m_ma
FROM real_rates
ORDER BY year_month;


-- QUERY: q2_fx_returns_rolling_volatility_vix_regimes
WITH fx_market_monthly AS (
    SELECT
        year_month,
        obs_year,
        MAX(CASE WHEN indicator_key = 'USD_BRL_SPOT'       THEN month_end_value END) AS usd_brl_spot,
        MAX(CASE WHEN indicator_key = 'BR_PTAX_SELL'       THEN month_end_value END) AS br_ptax_sell,
        MAX(CASE WHEN indicator_key = 'GLOBAL_VIX'         THEN month_end_value END) AS vix_close,
        MAX(CASE WHEN indicator_key = 'GLOBAL_COMMODITIES' THEN month_end_value END) AS commodity_index
    FROM vw_monthly_latest_observations
    WHERE indicator_key IN ('USD_BRL_SPOT', 'BR_PTAX_SELL', 'GLOBAL_VIX', 'GLOBAL_COMMODITIES')
    GROUP BY year_month, obs_year
),
     fx_returns AS (
         SELECT
             year_month,
             obs_year,
             usd_brl_spot,
             br_ptax_sell,
             vix_close,
             commodity_index,
             ((usd_brl_spot / NULLIF(LAG(usd_brl_spot, 1) OVER (ORDER BY year_month), 0.0)) - 1.0) * 100.0 AS usd_brl_mom_pct,
             ((commodity_index / NULLIF(LAG(commodity_index, 12) OVER (ORDER BY year_month), 0.0)) - 1.0) * 100.0 AS commodity_yoy_pct
         FROM fx_market_monthly
         WHERE usd_brl_spot IS NOT NULL
           AND vix_close IS NOT NULL
     ),
     rolling_risk AS (
         SELECT
             year_month,
             obs_year,
             ROUND(usd_brl_spot, 4) AS usd_brl_spot,
             ROUND(br_ptax_sell, 4) AS br_ptax_sell,
             ROUND(usd_brl_mom_pct, 2) AS usd_brl_mom_pct,
             ROUND(
                     AVG(usd_brl_mom_pct) OVER (
                ORDER BY year_month
                ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
            ),
                     2
             ) AS rolling_12m_avg_ret_pct,
             ROUND(
                     MAX(0.0,
                         AVG(usd_brl_mom_pct * usd_brl_mom_pct) OVER (
                                                                    ORDER BY year_month
                    ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                )
                             - (
                                                                    AVG(usd_brl_mom_pct) OVER (
                        ORDER BY year_month
                        ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                    )
                    * AVG(usd_brl_mom_pct) OVER (
                        ORDER BY year_month
                        ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                    )
                                                                    )
                     ),
                     2
             ) AS rolling_12m_ret_variance,
             ROUND(
                     ((usd_brl_spot / NULLIF(
                             MAX(usd_brl_spot) OVER (
                                 ORDER BY year_month
                    ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                ),
                             0.0
                                      )) - 1.0) * 100.0,
                     2
             ) AS pct_from_12m_high,
             ROUND(vix_close, 2) AS vix_close,
             ROUND(commodity_yoy_pct, 2) AS commodity_yoy_pct,
             NTILE(4) OVER (ORDER BY vix_close) AS vix_quartile
         FROM fx_returns
         WHERE usd_brl_mom_pct IS NOT NULL
     )
SELECT
    year_month,
    usd_brl_spot,
    br_ptax_sell,
    usd_brl_mom_pct,
    rolling_12m_avg_ret_pct,
    rolling_12m_ret_variance,
    pct_from_12m_high,
    vix_close,
    CASE vix_quartile
        WHEN 1 THEN 'Q1: Low Volatility'
        WHEN 2 THEN 'Q2: Moderate Calm'
        WHEN 3 THEN 'Q3: Elevated Risk'
        ELSE        'Q4: Global Stress'
        END AS global_vix_regime,
    commodity_yoy_pct
FROM rolling_risk
ORDER BY year_month;


-- QUERY: q3_labor_market_phillips_divergence
WITH labor_long AS (
    SELECT
        country_iso3,
        country_name,
        year_month,
        obs_year,
        month_end_value AS unemployment_rate,
        month_end_value - LAG(month_end_value, 12) OVER (
            PARTITION BY country_iso3
            ORDER BY year_month
        ) AS unemp_yoy_change_pp,
        RANK() OVER (
            PARTITION BY country_iso3
            ORDER BY month_end_value DESC
        ) AS peak_unemp_rank
    FROM vw_monthly_latest_observations
    WHERE indicator_key IN ('US_UNEMPLOYMENT', 'BR_UNEMPLOYMENT_PNADC')
)
SELECT
    year_month,
    MAX(CASE WHEN country_iso3 = 'USA' THEN ROUND(unemployment_rate, 2) END)   AS us_unemp_pct,
    MAX(CASE WHEN country_iso3 = 'USA' THEN ROUND(unemp_yoy_change_pp, 2) END) AS us_unemp_yoy_pp,
    MAX(CASE WHEN country_iso3 = 'USA' THEN peak_unemp_rank END)               AS us_stress_rank,
    MAX(CASE WHEN country_iso3 = 'BRA' THEN ROUND(unemployment_rate, 2) END)   AS br_unemp_pct,
    MAX(CASE WHEN country_iso3 = 'BRA' THEN ROUND(unemp_yoy_change_pp, 2) END) AS br_unemp_yoy_pp,
    MAX(CASE WHEN country_iso3 = 'BRA' THEN peak_unemp_rank END)               AS br_stress_rank,
    ROUND(
            MAX(CASE WHEN country_iso3 = 'BRA' THEN unemployment_rate END)
                - MAX(CASE WHEN country_iso3 = 'USA' THEN unemployment_rate END),
            2
    ) AS br_minus_us_unemp_gap_pp
FROM labor_long
GROUP BY year_month
HAVING us_unemp_pct IS NOT NULL
   AND br_unemp_pct IS NOT NULL
ORDER BY year_month;


-- QUERY: q4_annual_structural_inequality_growth_panel
WITH annual_pivoted AS (
    SELECT
        country_iso3,
        country_name,
        obs_year,
        MAX(CASE WHEN indicator_key IN ('US_GDP_GROWTH_WDI', 'BR_GDP_GROWTH_WDI') THEN annual_avg_value END) AS real_gdp_growth_pct,
        MAX(CASE WHEN indicator_key IN ('US_GINI_WDI', 'BR_GINI_WDI')             THEN annual_avg_value END) AS gini_index,
        MAX(CASE WHEN indicator_key IN ('US_LFPR_WDI', 'BR_LFPR_WDI')             THEN annual_avg_value END) AS lfpr_total_pct,
        MAX(CASE WHEN indicator_key IN ('US_FED_FUNDS', 'BR_SELIC_TARGET')        THEN annual_avg_value END) AS avg_policy_rate_pct,
        MAX(CASE WHEN indicator_key = 'USD_BRL_SPOT'                              THEN annual_avg_value END) AS avg_usd_brl
    FROM vw_annual_country_panel
    GROUP BY country_iso3, country_name, obs_year
)
SELECT
    country_iso3,
    country_name,
    obs_year,
    ROUND(real_gdp_growth_pct, 2) AS real_gdp_growth_pct,
    ROUND(gini_index, 2)          AS gini_index,
    ROUND(
            gini_index - FIRST_VALUE(gini_index) OVER (
            PARTITION BY country_iso3
            ORDER BY CASE WHEN gini_index IS NOT NULL THEN 0 ELSE 1 END, obs_year
        ),
            2
    ) AS gini_change_since_first_obs,
    ROUND(lfpr_total_pct, 2)      AS lfpr_total_pct,
    ROUND(avg_policy_rate_pct, 2) AS avg_policy_rate_pct,
    ROUND(avg_usd_brl, 4)         AS avg_usd_brl
FROM annual_pivoted
ORDER BY obs_year, country_iso3;


-- QUERY: q5_warehouse_data_quality_audit
WITH latest_runs AS (
    SELECT
        source_id,
        status AS last_etl_status,
        rows_upserted AS last_rows_upserted,
        run_timestamp AS last_run_timestamp,
        ROW_NUMBER() OVER (
            PARTITION BY source_id
            ORDER BY run_id DESC
        ) AS rn
    FROM etl_pipeline_runs
)
SELECT
    i.source_id,
    s.source_name,
    i.country_iso3,
    i.category,
    i.frequency,
    i.indicator_key,
    COUNT(f.obs_id) AS total_observations,
    MIN(f.obs_date) AS earliest_date,
    MAX(f.obs_date) AS latest_date,
    COALESCE(lr.last_etl_status, 'NOT_RUN') AS last_etl_status,
    lr.last_run_timestamp
FROM dim_indicators AS i
         INNER JOIN dim_sources AS s
                    ON i.source_id = s.source_id
         LEFT JOIN fact_macro_observations AS f
                   ON i.indicator_key = f.indicator_key
         LEFT JOIN latest_runs AS lr
                   ON i.source_id = lr.source_id
                       AND lr.rn = 1
GROUP BY
    i.source_id,
    s.source_name,
    i.country_iso3,
    i.category,
    i.frequency,
    i.indicator_key,
    lr.last_etl_status,
    lr.last_run_timestamp
ORDER BY
    i.source_id,
    i.country_iso3,
    i.indicator_key;