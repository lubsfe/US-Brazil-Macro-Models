# ------------------------------------------------------------------------------
# main.R
# Top-level orchestrator for US-Brazil Inequality, Wage Dispersion & Labor Dynamics
# ------------------------------------------------------------------------------

run_full_pipeline <- function(force_refresh = TRUE) {
  start_time <- proc.time()
  
  # Locate module directory whether run from RStudio .Rproj or repository root
  script_dir <- if (file.exists("01_config.R")) {
    "."
  } else if (dir.exists("inequality_labor_dynamics")) {
    "inequality_labor_dynamics"
  } else {
    stop("Cannot locate 01_config.R. Open inequality_labor_dynamics.Rproj in RStudio.")
  }
  
  # Optionally clear cached pipeline objects so main.R performs a fresh live API run
  if (isTRUE(force_refresh)) {
    cached_objs <- intersect(
      c("raw_data", "ingestion_summary", "cleaned_data", "cleaning_snapshot", "econ_results", "dashboard_plot"),
      ls(envir = .GlobalEnv)
    )
    if (length(cached_objs) > 0) {
      rm(list = cached_objs, envir = .GlobalEnv)
    }
  }
  
  cat("==============================================================================\n")
  cat("  US-BRAZIL INEQUALITY, WAGE DISPERSION & LABOR PARTICIPATION PIPELINE (R)    \n")
  cat("==============================================================================\n\n")
  
  modules <- c(
    "01_config.R",
    "02_data_ingestion.R",
    "03_data_cleaning.R",
    "04_econometric_analysis.R",
    "05_visualization.R"
  )
  
  for (mod in modules) {
    mod_path <- file.path(script_dir, mod)
    cat(sprintf("\n>>> Sourcing module: %s\n", mod))
    source(mod_path, local = FALSE)
  }
  
  # Verify generated portfolio artifacts
  expected_files <- c(
    "us_brazil_inequality_labor_dynamics.png",
    "us_brazil_inequality_labor_panel.csv",
    "us_brazil_econometric_summary.csv"
  )
  
  artifact_status <- tibble::tibble(
    artifact  = expected_files,
    exists    = file.exists(file.path(PROJECT_DIR, expected_files)),
    size_kb   = round(file.info(file.path(PROJECT_DIR, expected_files))$size / 1024, 1)
  )
  
  elapsed_sec <- round((proc.time() - start_time)[["elapsed"]], 2)
  
  cat("\n==============================================================================\n")
  cat(sprintf("  PIPELINE COMPLETE IN %.2f SECONDS — GENERATED ARTIFACTS\n", elapsed_sec))
  cat("==============================================================================\n")
  print(as.data.frame(artifact_status), row.names = FALSE)
  
  invisible(list(
    raw_data     = raw_data,
    cleaned_data = cleaned_data,
    econ_results = econ_results,
    plot         = dashboard_plot
  ))
}

# Execute end-to-end pipeline when sourced in RStudio or run via Rscript
pipeline_outputs <- run_full_pipeline(force_refresh = TRUE)