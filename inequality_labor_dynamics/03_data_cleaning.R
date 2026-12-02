# ------------------------------------------------------------------------------
# 03_data_cleaning.R
# Panel alignment, real wage indexing, inequality ratios, and gender LFPR gaps
# ------------------------------------------------------------------------------

# Ensure upstream config and raw ingestion objects exist if sourced standalone
if (!exists("WB_INDICATORS")) {
  config_path <- if (file.exists("01_config.R")) "01_config.R" else "inequality_labor_dynamics/01_config.R"
  source(config_path)
}

if (!exists("raw_data")) {
  ingest_path <- if (file.exists("02_data_ingestion.R")) "02_data_ingestion.R" else "inequality_labor_dynamics/02_data_ingestion.R"
  source(ingest_path)
}

# 1. Build Unified Annual Cross-Country Panel (USA & Brazil)
build_annual_panel <- function(raw_data) {
  # Pivot World Bank annual indicators wide by country and year
  wb_wide <- raw_data$wb %>%
    select(country, country_iso3, year, metric_name, value) %>%
    pivot_wider(names_from = metric_name, values_from = value)
  
  # Annualize US high-frequency FRED/BLS series
  us_hf_annual <- raw_data$fred %>%
    group_by(country, year, metric_name) %>%
    summarise(
      annual_mean = mean(value, na.rm = TRUE),
      n_periods   = n(),
      .groups     = "drop"
    ) %>%
    # Require full 4 quarters for annual wage average (or >= 6 months for monthly series)
    filter(
      (metric_name == "us_real_weekly_wage" & n_periods >= 3) |
        (metric_name != "us_real_weekly_wage" & n_periods >= 6)
    ) %>%
    select(-n_periods) %>%
    pivot_wider(names_from = metric_name, values_from = annual_mean) %>%
    rename(annual_real_wage_local = us_real_weekly_wage)
  
  # Annualize Brazil high-frequency BCB/PNADC series (require >= 6 months per year)
  br_hf_annual <- raw_data$bcb %>%
    group_by(country, year, metric_name) %>%
    summarise(
      annual_mean = mean(value, na.rm = TRUE),
      n_months    = n(),
      .groups     = "drop"
    ) %>%
    filter(n_months >= 6) %>%
    select(-n_months) %>%
    pivot_wider(names_from = metric_name, values_from = annual_mean) %>%
    rename(annual_real_wage_local = br_real_monthly_wage)
  
  hf_annual <- bind_rows(us_hf_annual, br_hf_annual)
  
  # Join annual WDI panel with annualized national wage/labor series & engineer features
  wb_wide %>%
    left_join(hf_annual, by = c("country", "year")) %>%
    arrange(country, year) %>%
    group_by(country) %>%
    mutate(
      # Tail income dispersion metrics
      top10_bottom20_ratio = income_share_top10 / income_share_bottom20,
      middle70_share       = 100 - income_share_top10 - income_share_bottom20,
      gini_yoy_change      = gini_index - lag(gini_index),
      
      # Gender labor force participation gap metrics (ILO harmonized series)
      gender_lfpr_gap_pp        = lfpr_male_pct - lfpr_female_pct,
      female_to_male_lfpr_ratio = lfpr_female_pct / lfpr_male_pct,
      gender_gap_yoy_change     = gender_lfpr_gap_pp - lag(gender_lfpr_gap_pp),
      
      # Indexed real wages (Base Year: 2012 = 100, common PNADC + FRED window)
      wage_base_2012       = first(annual_real_wage_local[year == 2012]),
      real_wage_index_2012 = (annual_real_wage_local / wage_base_2012) * 100,
      real_wage_yoy_pct    = (annual_real_wage_local / lag(annual_real_wage_local) - 1) * 100
    ) %>%
    ungroup() %>%
    select(-wage_base_2012)
}

# 2. Build Synchronized Quarterly Real Wage Panel (2012 Q1 - Present)
build_quarterly_wage_panel <- function(raw_data) {
  us_q <- raw_data$fred %>%
    filter(metric_name == "us_real_weekly_wage") %>%
    mutate(quarter_date = lubridate::floor_date(date, unit = "quarter")) %>%
    group_by(country, quarter_date) %>%
    summarise(
      real_wage_local = mean(value, na.rm = TRUE),
      wage_unit       = "Constant 1982-84 USD / Week",
      .groups         = "drop"
    )
  
  br_q <- raw_data$bcb %>%
    filter(metric_name == "br_real_monthly_wage") %>%
    mutate(quarter_date = lubridate::floor_date(date, unit = "quarter")) %>%
    group_by(country, quarter_date) %>%
    summarise(
      real_wage_local = mean(value, na.rm = TRUE),
      n_months        = n(),
      wage_unit       = "Constant Real BRL / Month",
      .groups         = "drop"
    ) %>%
    # PNAD Continua begins in March 2012 (2012 Q1 has 1 month); require 3 months thereafter
    filter(n_months == 3 | quarter_date == as.Date("2012-01-01")) %>%
    select(-n_months)
  
  bind_rows(us_q, br_q) %>%
    filter(quarter_date >= as.Date("2012-01-01")) %>%
    arrange(country, quarter_date) %>%
    group_by(country) %>%
    mutate(
      year                 = lubridate::year(quarter_date),
      quarter              = lubridate::quarter(quarter_date),
      base_2012q1          = first(real_wage_local[year == 2012]),
      real_wage_idx_2012q1 = (real_wage_local / base_2012q1) * 100,
      real_wage_yoy_pct    = (real_wage_local / lag(real_wage_local, 4) - 1) * 100
    ) %>%
    ungroup() %>%
    select(-base_2012q1)
}

# 3. Build Monthly High-Frequency Labor Trackers (US BLS Gender Gap & Brazil PNADC)
build_monthly_labor_panels <- function(raw_data) {
  us_monthly <- raw_data$fred %>%
    filter(metric_name %in% c("us_lfpr_male_bls", "us_lfpr_female_bls")) %>%
    select(country, date, year, metric_name, value) %>%
    pivot_wider(names_from = metric_name, values_from = value) %>%
    arrange(date) %>%
    mutate(
      gender_lfpr_gap_pp = us_lfpr_male_bls - us_lfpr_female_bls,
      female_male_ratio  = us_lfpr_female_bls / us_lfpr_male_bls
    )
  
  br_monthly <- raw_data$bcb %>%
    select(country, date, year, metric_name, value) %>%
    pivot_wider(names_from = metric_name, values_from = value) %>%
    arrange(date) %>%
    mutate(
      base_2012_wage       = first(br_real_monthly_wage[year == 2012]),
      br_real_wage_idx2012 = (br_real_monthly_wage / base_2012_wage) * 100
    ) %>%
    select(-base_2012_wage)
  
  list(
    us_monthly = us_monthly,
    br_monthly = br_monthly
  )
}

# 4. Master Cleaning Orchestrator & Diagnostic Summary
clean_and_engineer_panels <- function(raw_data) {
  message("=== CLEANING & ENGINEERING US-BRAZIL INEQUALITY & LABOR PANELS ===")
  annual_panel  <- build_annual_panel(raw_data)
  quarterly_wages <- build_quarterly_wage_panel(raw_data)
  monthly_panels  <- build_monthly_labor_panels(raw_data)
  
  list(
    annual_panel          = annual_panel,
    quarterly_wages       = quarterly_wages,
    us_monthly_gender_gap = monthly_panels$us_monthly,
    br_monthly_labor      = monthly_panels$br_monthly
  )
}

summarize_cleaned_panels <- function(cleaned_data) {
  cleaned_data$annual_panel %>%
    filter(year %in% c(2000, 2012, 2019, 2022, 2023, 2024)) %>%
    select(
      country,
      year,
      gini_index,
      top10_bottom20_ratio,
      gender_lfpr_gap_pp,
      real_wage_index_2012
    ) %>%
    mutate(across(where(is.numeric) & !matches("^year$"), ~ round(.x, 2)))
}

# Execute when sourced directly
cleaned_data <- clean_and_engineer_panels(raw_data)
cleaning_snapshot <- summarize_cleaned_panels(cleaned_data)

cat("\n--- CLEANED PANEL DIMENSIONS ---\n")
cat(sprintf("  annual_panel:          %d rows x %d cols\n", nrow(cleaned_data$annual_panel), ncol(cleaned_data$annual_panel)))
cat(sprintf("  quarterly_wages:       %d rows x %d cols\n", nrow(cleaned_data$quarterly_wages), ncol(cleaned_data$quarterly_wages)))
cat(sprintf("  us_monthly_gender_gap: %d rows x %d cols\n", nrow(cleaned_data$us_monthly_gender_gap), ncol(cleaned_data$us_monthly_gender_gap)))
cat(sprintf("  br_monthly_labor:      %d rows x %d cols\n", nrow(cleaned_data$br_monthly_labor), ncol(cleaned_data$br_monthly_labor)))

cat("\n--- BENCHMARK SNAPSHOT (KEY YEARS: US VS. BRAZIL) ---\n")
print(as.data.frame(cleaning_snapshot), row.names = FALSE)