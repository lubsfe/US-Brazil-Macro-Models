# ------------------------------------------------------------------------------
# 05_visualization.R
# Multi-panel ggplot2 + patchwork dashboard and cleaned CSV artifact exports
# ------------------------------------------------------------------------------

if (!exists("WB_INDICATORS")) {
  config_path <- if (file.exists("01_config.R")) "01_config.R" else "inequality_labor_dynamics/01_config.R"
  source(config_path)
}

if (!exists("cleaned_data")) {
  clean_path <- if (file.exists("03_data_cleaning.R")) "03_data_cleaning.R" else "inequality_labor_dynamics/03_data_cleaning.R"
  source(clean_path)
}

if (!exists("econ_results")) {
  econ_path <- if (file.exists("04_econometric_analysis.R")) "04_econometric_analysis.R" else "inequality_labor_dynamics/04_econometric_analysis.R"
  source(econ_path)
}

# 1. Build 4-Panel Comparative ggplot2 Dashboard
build_comparative_dashboard <- function(cleaned_data) {
  annual_df <- cleaned_data$annual_panel
  quarterly_df <- cleaned_data$quarterly_wages
  
  # Panel A: Gini Coefficient Trajectories (2000 - Present)
  gini_df <- annual_df %>% filter(!is.na(gini_index))
  p_gini <- ggplot(gini_df, aes(x = year, y = gini_index, color = country, fill = country)) +
    geom_smooth(
      method = "lm", formula = y ~ x, alpha = 0.14,
      linewidth = 0.7, linetype = "dashed", show.legend = FALSE
    ) +
    geom_line(linewidth = 1.1) +
    geom_point(size = 2.0) +
    scale_color_manual(values = COUNTRY_PALETTE) +
    scale_fill_manual(values = COUNTRY_PALETTE) +
    scale_x_continuous(breaks = seq(2000, 2026, by = 4)) +
    labs(
      title = "A. Income Inequality Trajectories (Gini Index)",
      subtitle = "Brazil narrows -0.29 pts/yr (p < 0.001) while US edges higher (+0.03 pts/yr)",
      x = NULL,
      y = "Gini Coefficient (0-100)"
    ) +
    theme_macro_portfolio()
  
  # Panel B: Top 10% / Bottom 20% Income Share Ratio
  tail_df <- annual_df %>% filter(!is.na(top10_bottom20_ratio))
  p_tail <- ggplot(tail_df, aes(x = year, y = top10_bottom20_ratio, color = country)) +
    geom_line(linewidth = 1.1) +
    geom_point(size = 2.0) +
    scale_color_manual(values = COUNTRY_PALETTE) +
    scale_x_continuous(breaks = seq(2000, 2026, by = 4)) +
    scale_y_continuous(labels = scales::number_format(accuracy = 0.1, suffix = "x")) +
    labs(
      title = "B. Tail Income Dispersion (Top 10% / Bottom 20%)",
      subtitle = "Brazilian top-to-bottom income ratio compressed from 16.2x to 10.8x",
      x = NULL,
      y = "Income Share Multiple"
    ) +
    theme_macro_portfolio()
  
  # Panel C: Gender Labor Force Participation Gap (Male - Female, pp)
  gap_df <- annual_df %>% filter(!is.na(gender_lfpr_gap_pp))
  p_gap <- ggplot(gap_df, aes(x = year, y = gender_lfpr_gap_pp, color = country)) +
    geom_line(linewidth = 1.1) +
    geom_point(size = 1.9) +
    scale_color_manual(values = COUNTRY_PALETTE) +
    scale_x_continuous(breaks = seq(2000, 2026, by = 4)) +
    scale_y_continuous(labels = scales::number_format(accuracy = 0.1, suffix = " pp")) +
    labs(
      title = "C. Gender Labor Participation Gap (Male - Female)",
      subtitle = "ILO-harmonized LFPR gap narrowing across both economies (2000-2025)",
      x = "Year",
      y = "Percentage Points (pp)"
    ) +
    theme_macro_portfolio()
  
  # Panel D: Synchronized Quarterly Real Wage Index (2012 Q1 = 100)
  wage_df <- quarterly_df %>% filter(!is.na(real_wage_idx_2012q1))
  p_wage <- ggplot(wage_df, aes(x = quarter_date, y = real_wage_idx_2012q1, color = country)) +
    geom_hline(yintercept = 100, linetype = "dotted", color = "#7F8C8D", linewidth = 0.7) +
    geom_line(linewidth = 1.05) +
    geom_point(size = 1.1) +
    scale_color_manual(values = COUNTRY_PALETTE) +
    scale_x_date(date_breaks = "2 years", date_labels = "%Y") +
    labs(
      title = "D. Real Wage Growth Trajectory (2012 Q1 = 100)",
      subtitle = "US real weekly earnings (FRED) vs. Brazil real monthly earnings (BCB/PNADC)",
      x = "Quarter",
      y = "Real Wage Index (2012 Q1 = 100)"
    ) +
    theme_macro_portfolio()
  
  # Combine all 4 panels via patchwork with a single unified legend
  (p_gini + p_tail) / (p_gap + p_wage) +
    plot_layout(guides = "collect") +
    plot_annotation(
      title = "US-Brazil Income Inequality, Real Wage Dispersion & Labor Participation Dynamics",
      subtitle = "Comparative longitudinal analysis using World Bank WDI, Federal Reserve (FRED/BLS), and Banco Central do Brasil (IBGE PNADC)",
      caption = "Sources: World Bank WDI (SI.POV.GINI, SI.DST.*, SL.TLF.CACT.*), FRED (LES1252881600Q), and BCB SGS (24381). Note: Dashed lines in Panel A show OLS trends +/- 95% CI.",
      theme = theme(
        plot.title = element_text(face = "bold", size = 14, color = "#1C2833"),
        plot.subtitle = element_text(size = 10.5, color = "#566573", margin = margin(b = 10)),
        plot.caption = element_text(size = 8.5, color = "#7F8C8D", hjust = 0),
        legend.position = "bottom"
      )
    )
}

# 2. Export Artifacts (PNG Chart + Cleaned Panel & Regression CSVs)
export_portfolio_outputs <- function(cleaned_data, econ_results, output_dir = PROJECT_DIR) {
  message("=== EXPORTING VISUALIZATION & CLEANED CSV DATASETS ===")
  
  chart_path <- file.path(output_dir, "us_brazil_inequality_labor_dynamics.png")
  panel_csv_path <- file.path(output_dir, "us_brazil_inequality_labor_panel.csv")
  econ_csv_path <- file.path(output_dir, "us_brazil_econometric_summary.csv")
  
  dashboard_plot <- build_comparative_dashboard(cleaned_data)
  
  ggsave(
    filename = chart_path,
    plot = dashboard_plot,
    width = 13,
    height = 9.5,
    dpi = 300,
    bg = "white"
  )
  
  annual_export <- cleaned_data$annual_panel %>%
    mutate(across(where(is.numeric) & !matches("^year$"), ~ round(.x, 4)))
  
  readr::write_csv(annual_export, panel_csv_path)
  readr::write_csv(econ_results$divergence_tests, econ_csv_path)
  
  cat(sprintf("  Saved chart:     %s\n", basename(chart_path)))
  cat(sprintf("  Saved panel CSV: %s (%d rows x %d cols)\n", basename(panel_csv_path), nrow(annual_export), ncol(annual_export)))
  cat(sprintf("  Saved stats CSV: %s (%d rows x %d cols)\n", basename(econ_csv_path), nrow(econ_results$divergence_tests), ncol(econ_results$divergence_tests)))
  
  invisible(dashboard_plot)
}

# Execute when sourced directly and display in RStudio Plots pane
dashboard_plot <- export_portfolio_outputs(cleaned_data, econ_results, output_dir = PROJECT_DIR)
print(dashboard_plot)