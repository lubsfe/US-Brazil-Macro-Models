# ------------------------------------------------------------------------------
# 01_config.R
# Shared configuration, package management, API registries, and ggplot2 theme
# ------------------------------------------------------------------------------

options(stringsAsFactors = FALSE, scipen = 999, timeout = 30)

# 1. Auto-install and load required packages
REQUIRED_PACKAGES <- c("tidyverse", "jsonlite", "scales", "patchwork")

missing_pkgs <- REQUIRED_PACKAGES[!(REQUIRED_PACKAGES %in% installed.packages()[, "Package"])]
if (length(missing_pkgs) > 0) {
  message("Installing missing R packages: ", paste(missing_pkgs, collapse = ", "))
  install.packages(missing_pkgs, repos = "https://cloud.r-project.org")
}

suppressPackageStartupMessages({
  library(tidyverse)
  library(jsonlite)
  library(scales)
  library(patchwork)
})

# 2. Resolve project directory cleanly from either repo root or subfolder
PROJECT_DIR <- if (dir.exists("inequality_labor_dynamics")) {
  normalizePath("inequality_labor_dynamics", winslash = "/", mustWork = TRUE)
} else {
  normalizePath(".", winslash = "/", mustWork = TRUE)
}

# 3. Sample Window & Country Parameters
START_YEAR <- 2000
END_YEAR <- as.integer(format(Sys.Date(), "%Y"))
COUNTRIES <- c("USA", "BRA")

# 4. Official API Indicator Registries (Zero API keys required)
# World Bank WDI Annual Series (Gini, Income Shares, ILO Modeled Participation & Unemployment)
WB_INDICATORS <- tribble(
  ~indicator_id,       ~metric_name,              ~category,
  "SI.POV.GINI",       "gini_index",              "inequality",
  "SI.DST.10TH.10",    "income_share_top10",      "inequality",
  "SI.DST.FRST.20",    "income_share_bottom20",   "inequality",
  "SL.TLF.CACT.ZS",    "lfpr_total_pct",          "labor_participation",
  "SL.TLF.CACT.FE.ZS", "lfpr_female_pct",         "labor_participation",
  "SL.TLF.CACT.MA.ZS", "lfpr_male_pct",           "labor_participation",
  "SL.UEM.TOTL.ZS",    "unemployment_total_pct",  "labor_market"
)

# FRED Direct CSV Series (US Real Weekly Earnings & BLS Gender Participation)
FRED_SERIES <- tribble(
  ~series_id,        ~metric_name,            ~frequency,
  "LES1252881600Q",  "us_real_weekly_wage",   "quarterly",
  "LNS11300001",     "us_lfpr_male_bls",      "monthly",
  "LNS11300002",     "us_lfpr_female_bls",    "monthly"
)

# Banco Central do Brasil (BCB SGS) PNAD Continua Series (Brazil Real Earnings & Participation)
BCB_SERIES <- tribble(
  ~series_id, ~metric_name,              ~frequency,
  24381L,     "br_real_monthly_wage",    "monthly",
  24379L,     "br_lfpr_total_pnadc",     "monthly",
  24369L,     "br_unemployment_pnadc",   "monthly"
)

# 5. Publication-Quality Portfolio Styling
COUNTRY_PALETTE <- c(
  "United States" = "#1B4F72",
  "Brazil"        = "#1E8449"
)

GENDER_PALETTE <- c(
  "Male"   = "#2874A6",
  "Female" = "#C0392B"
)

theme_macro_portfolio <- function(base_size = 11) {
  theme_minimal(base_size = base_size) +
    theme(
      plot.title = element_text(face = "bold", size = base_size + 2, color = "#1C2833"),
      plot.subtitle = element_text(size = base_size - 0.5, color = "#566573", margin = margin(b = 8)),
      plot.caption = element_text(size = base_size - 2, color = "#7F8C8D", hjust = 0),
      panel.grid.minor = element_blank(),
      panel.grid.major = element_line(color = "#EAECEE", linewidth = 0.4),
      strip.text = element_text(face = "bold", color = "#1C2833"),
      legend.position = "bottom",
      legend.title = element_blank(),
      axis.title = element_text(size = base_size - 0.5, color = "#2C3E50")
    )
}

cat(sprintf("[01_config.R] Loaded successfully. Project directory: %s\n", PROJECT_DIR))