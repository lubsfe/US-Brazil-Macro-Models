# ------------------------------------------------------------------------------
# 04_econometric_analysis.R
# Secular trend regressions, US-Brazil convergence tests, and labor-inequality links
# ------------------------------------------------------------------------------

# Ensure upstream scripts are loaded if sourced standalone
if (!exists("WB_INDICATORS")) {
  config_path <- if (file.exists("01_config.R")) "01_config.R" else "inequality_labor_dynamics/01_config.R"
  source(config_path)
}

if (!exists("cleaned_data")) {
  clean_path <- if (file.exists("03_data_cleaning.R")) "03_data_cleaning.R" else "inequality_labor_dynamics/03_data_cleaning.R"
  source(clean_path)
}

# Helper: Extract tidy OLS statistics from an lm() object without external dependencies
extract_ols_row <- function(fit, term_name) {
  coef_mat <- summary(fit)$coefficients
  if (!(term_name %in% rownames(coef_mat))) {
    return(tibble(
      estimate  = NA_real_,
      std_error = NA_real_,
      t_stat    = NA_real_,
      p_value   = NA_real_
    ))
  }
  
  tibble(
    estimate  = unname(coef_mat[term_name, "Estimate"]),
    std_error = unname(coef_mat[term_name, "Std. Error"]),
    t_stat    = unname(coef_mat[term_name, "t value"]),
    p_value   = unname(coef_mat[term_name, "Pr(>|t|)"])
  )
}

# 1. Country-Specific Secular Time Trend Regressions
estimate_trend_models <- function(annual_panel) {
  metrics_spec <- tribble(
    ~metric_col,            ~metric_label,
    "gini_index",           "Gini Coefficient (0-100)",
    "top10_bottom20_ratio", "Top 10% / Bottom 20% Income Ratio",
    "gender_lfpr_gap_pp",   "Gender LFPR Gap (Male - Female, pp)",
    "lfpr_female_pct",      "Female Labor Participation Rate (%)",
    "real_wage_index_2012", "Real Wage Index (2012 = 100)"
  )
  
  crossing(
    country = c("United States", "Brazil"),
    metrics_spec
  ) %>%
    pmap_dfr(function(country, metric_col, metric_label) {
      sub_df <- annual_panel %>%
        filter(.data$country == !!country, !is.na(.data[[metric_col]])) %>%
        arrange(year)
      
      if (nrow(sub_df) < 5) {
        return(tibble())
      }
      
      fml <- as.formula(paste(metric_col, "~ year"))
      fit <- lm(fml, data = sub_df)
      stats_row <- extract_ols_row(fit, "year")
      
      tibble(
        country       = country,
        metric        = metric_label,
        sample_span   = sprintf("%d-%d", min(sub_df$year), max(sub_df$year)),
        n_obs         = nrow(sub_df),
        annual_slope  = round(stats_row$estimate, 4),
        std_error     = round(stats_row$std_error, 4),
        t_stat        = round(stats_row$t_stat, 3),
        p_value       = round(stats_row$p_value, 4),
        r_squared     = round(summary(fit)$r.squared, 4)
      )
    })
}

# 2. Cross-Country Convergence / Divergence Interaction Models
# Specification: Y_{i,t} = b0 + b1*Brazil_i + b2*(year - 2012) + b3*[Brazil_i * (year - 2012)] + e_{i,t}
estimate_divergence_interactions <- function(annual_panel) {
  metrics_spec <- tribble(
    ~metric_col,            ~metric_label,
    "gini_index",           "Gini Coefficient (0-100)",
    "top10_bottom20_ratio", "Top 10% / Bottom 20% Income Ratio",
    "gender_lfpr_gap_pp",   "Gender LFPR Gap (Male - Female, pp)",
    "real_wage_index_2012", "Real Wage Index (2012 = 100)"
  )
  
  panel_centered <- annual_panel %>%
    mutate(
      is_brazil     = if_else(country == "Brazil", 1L, 0L),
      year_centered = year - 2012L
    )
  
  pmap_dfr(metrics_spec, function(metric_col, metric_label) {
    sub_df <- panel_centered %>%
      filter(!is.na(.data[[metric_col]]))
    
    fml <- as.formula(paste(metric_col, "~ is_brazil * year_centered"))
    fit <- lm(fml, data = sub_df)
    
    level_diff <- extract_ols_row(fit, "is_brazil")
    us_trend   <- extract_ols_row(fit, "year_centered")
    diff_slope <- extract_ols_row(fit, "is_brazil:year_centered")
    
    regime_direction <- case_when(
      diff_slope$p_value >= 0.05 ~ "No Significant Slope Divergence (p >= 0.05)",
      (level_diff$estimate > 0 & diff_slope$estimate < 0) |
        (level_diff$estimate < 0 & diff_slope$estimate > 0) ~ "Statistically Converging",
      TRUE ~ "Statistically Diverging"
    )
    
    tibble(
      metric                 = metric_label,
      n_obs                  = nrow(sub_df),
      brazil_gap_at_2012     = round(level_diff$estimate, 3),
      us_annual_trend        = round(us_trend$estimate, 4),
      brazil_diff_slope      = round(diff_slope$estimate, 4),
      interaction_t_stat     = round(diff_slope$t_stat, 3),
      interaction_p_value    = round(diff_slope$p_value, 4),
      r_squared              = round(summary(fit)$r.squared, 4),
      structural_trajectory  = regime_direction
    )
  })
}

# 3. Within-Country Labor Market & Inequality Transmission Regressions
estimate_labor_inequality_links <- function(annual_panel) {
  map_dfr(c("United States", "Brazil"), function(ctry) {
    sub_df <- annual_panel %>%
      filter(
        country == ctry,
        !is.na(gini_index),
        !is.na(unemployment_total_pct),
        !is.na(lfpr_female_pct)
      )
    
    if (nrow(sub_df) < 6) {
      return(tibble())
    }
    
    fit <- lm(gini_index ~ unemployment_total_pct + lfpr_female_pct + year, data = sub_df)
    u_stats  <- extract_ols_row(fit, "unemployment_total_pct")
    fe_stats <- extract_ols_row(fit, "lfpr_female_pct")
    
    tibble(
      country            = ctry,
      n_obs              = nrow(sub_df),
      unemp_coef_on_gini = round(u_stats$estimate, 4),
      unemp_p_value      = round(u_stats$p_value, 4),
      fem_lfpr_on_gini   = round(fe_stats$estimate, 4),
      fem_lfpr_p_value   = round(fe_stats$p_value, 4),
      r_squared          = round(summary(fit)$r.squared, 4)
    )
  })
}

# 4. Macro-Institutional Regime Averages (2000-Present)
summarize_regime_periods <- function(annual_panel) {
  annual_panel %>%
    mutate(
      macro_regime = case_when(
        year <= 2007 ~ "1. 2000-2007 (Commodity Boom / Pre-GFC)",
        year <= 2013 ~ "2. 2008-2013 (GFC & BR Inclusion Peak)",
        year <= 2019 ~ "3. 2014-2019 (BR Recession / US Expansion)",
        TRUE         ~ "4. 2020-Present (COVID & Post-Pandemic)"
      )
    ) %>%
    group_by(country, macro_regime) %>%
    summarise(
      avg_gini             = round(mean(gini_index, na.rm = TRUE), 2),
      avg_top10_bot20      = round(mean(top10_bottom20_ratio, na.rm = TRUE), 2),
      avg_gender_gap_pp    = round(mean(gender_lfpr_gap_pp, na.rm = TRUE), 2),
      avg_unemployment_pct = round(mean(unemployment_total_pct, na.rm = TRUE), 2),
      avg_real_wage_idx    = round(mean(real_wage_index_2012, na.rm = TRUE), 2),
      .groups              = "drop"
    ) %>%
    arrange(macro_regime, country)
}

# 5. Master Econometric Analysis Orchestrator
run_econometric_analysis <- function(cleaned_data) {
  message("=== RUNNING COMPARATIVE ECONOMETRIC & STRUCTURAL ANALYSIS ===")
  annual_panel <- cleaned_data$annual_panel
  
  trend_models     <- estimate_trend_models(annual_panel)
  divergence_tests <- estimate_divergence_interactions(annual_panel)
  labor_links      <- estimate_labor_inequality_links(annual_panel)
  regime_summary   <- summarize_regime_periods(annual_panel)
  
  list(
    trend_models          = trend_models,
    divergence_tests      = divergence_tests,
    labor_inequality_links = labor_links,
    regime_summary        = regime_summary
  )
}

# Execute when sourced directly
econ_results <- run_econometric_analysis(cleaned_data)

cat("\n--- 1. COUNTRY-SPECIFIC SECULAR TREND REGRESSIONS ---\n")
print(as.data.frame(econ_results$trend_models), row.names = FALSE)

cat("\n--- 2. CROSS-COUNTRY CONVERGENCE / DIVERGENCE INTERACTION TESTS ---\n")
print(as.data.frame(econ_results$divergence_tests), row.names = FALSE)

cat("\n--- 3. WITHIN-COUNTRY LABOR MARKET & GINI TRANSMISSION ---\n")
print(as.data.frame(econ_results$labor_inequality_links), row.names = FALSE)

cat("\n--- 4. MACRO-INSTITUTIONAL REGIME PERIOD AVERAGES ---\n")
print(as.data.frame(econ_results$regime_summary), row.names = FALSE)