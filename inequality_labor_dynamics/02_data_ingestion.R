# ------------------------------------------------------------------------------
# 02_data_ingestion.R
# Live API ingestion from World Bank WDI, FRED, and Banco Central do Brasil (SGS)
# ------------------------------------------------------------------------------

# Ensure configuration is loaded if this script is sourced standalone
if (!exists("WB_INDICATORS")) {
  config_path <- if (file.exists("01_config.R")) "01_config.R" else "inequality_labor_dynamics/01_config.R"
  source(config_path)
}

# 1. Resilient HTTP download helper for JSON APIs (World Bank & BCB SGS)
fetch_to_tempfile <- function(url, accept_header = "application/json", max_retries = 4, pause_sec = 1.5) {
  tmp_file <- tempfile()
  req_headers <- c(
    "User-Agent" = "Mozilla/5.0",
    "Accept" = accept_header
  )
  
  for (attempt in seq_len(max_retries)) {
    status <- tryCatch(
      {
        download.file(
          url = url,
          destfile = tmp_file,
          mode = "wb",
          quiet = TRUE,
          headers = req_headers
        )
        0L
      },
      error = function(e) 1L,
      warning = function(w) 1L
    )
    
    if (status == 0L && file.exists(tmp_file) && file.info(tmp_file)$size > 0) {
      return(tmp_file)
    }
    
    if (attempt < max_retries) {
      Sys.sleep(pause_sec * attempt)
    }
  }
  
  unlink(tmp_file)
  stop(sprintf("Failed to fetch URL after %d attempts: %s", max_retries, url))
}

# 2. World Bank WDI JSON Fetcher
fetch_wb_indicator <- function(indicator_id, metric_name, category,
                               countries = COUNTRIES,
                               start_year = START_YEAR,
                               end_year = END_YEAR) {
  country_param <- paste(countries, collapse = ";")
  url <- sprintf(
    "https://api.worldbank.org/v2/country/%s/indicator/%s?format=json&date=%d:%d&per_page=1000",
    country_param, indicator_id, start_year, end_year
  )
  
  tmp_file <- fetch_to_tempfile(url, accept_header = "application/json")
  on.exit(unlink(tmp_file), add = TRUE)
  
  raw_json <- jsonlite::fromJSON(tmp_file, simplifyDataFrame = TRUE)
  
  if (length(raw_json) < 2 || is.null(raw_json[[2]])) {
    return(tibble())
  }
  
  df <- raw_json[[2]]
  
  tibble(
    source       = "World Bank WDI",
    series_id    = indicator_id,
    metric_name  = metric_name,
    category     = category,
    country_iso3 = as.character(df$countryiso3code),
    country      = as.character(df$country$value),
    year         = as.integer(df$date),
    value        = suppressWarnings(as.numeric(df$value))
  ) %>%
    filter(!is.na(value)) %>%
    arrange(country_iso3, year)
}

fetch_all_wb_data <- function() {
  pmap_dfr(WB_INDICATORS, function(indicator_id, metric_name, category) {
    message(sprintf("  [World Bank] Fetching %-22s (%s)...", metric_name, indicator_id))
    Sys.sleep(0.15)
    fetch_wb_indicator(indicator_id, metric_name, category)
  })
}

# 3. FRED Direct CSV Fetcher (uses native R libcurl stream to bypass Cloudflare header blocks)
fetch_fred_series <- function(series_id, metric_name, frequency,
                              start_year = START_YEAR, max_retries = 4) {
  url <- sprintf(
    "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=%d-01-01",
    series_id, start_year
  )
  
  df <- NULL
  for (attempt in seq_len(max_retries)) {
    df <- tryCatch(
      utils::read.csv(
        file = url,
        stringsAsFactors = FALSE,
        na.strings = c("", "NA", ".")
      ),
      error = function(e) NULL,
      warning = function(w) NULL
    )
    
    if (is.data.frame(df) && ncol(df) >= 2 && nrow(df) > 0) {
      break
    }
    
    if (attempt < max_retries) {
      Sys.sleep(1.5 * attempt)
    }
  }
  
  if (!is.data.frame(df) || ncol(df) < 2 || nrow(df) == 0) {
    stop(sprintf("Failed to fetch FRED series %s after %d attempts.", series_id, max_retries))
  }
  
  names(df)[1:2] <- c("date", "value")
  
  as_tibble(df) %>%
    transmute(
      source      = "FRED",
      series_id   = series_id,
      metric_name = metric_name,
      frequency   = frequency,
      country     = "United States",
      date        = as.Date(date),
      year        = as.integer(format(date, "%Y")),
      value       = suppressWarnings(as.numeric(value))
    ) %>%
    filter(!is.na(value), year >= start_year) %>%
    arrange(date)
}

fetch_all_fred_data <- function() {
  pmap_dfr(FRED_SERIES, function(series_id, metric_name, frequency) {
    message(sprintf("  [FRED]       Fetching %-22s (%s)...", metric_name, series_id))
    Sys.sleep(0.2)
    fetch_fred_series(series_id, metric_name, frequency)
  })
}

# 4. Banco Central do Brasil (BCB SGS) Chunked JSON Fetcher
fetch_bcb_series <- function(series_id, metric_name, frequency,
                             start_year = START_YEAR, end_year = END_YEAR) {
  # PNAD Continua series on BCB SGS begin in 2012
  effective_start <- max(start_year, 2012L)
  chunk_starts <- seq(effective_start, end_year, by = 8L)
  
  chunks <- map_dfr(chunk_starts, function(yr_start) {
    yr_end <- min(yr_start + 7L, end_year)
    url <- sprintf(
      "https://api.bcb.gov.br/dados/serie/bcdata.sgs.%d/dados?formato=json&dataInicial=01/01/%d&dataFinal=31/12/%d",
      series_id, yr_start, yr_end
    )
    
    tmp_file <- tryCatch(
      fetch_to_tempfile(url, accept_header = "application/json"),
      error = function(e) NULL
    )
    
    if (is.null(tmp_file)) {
      return(tibble())
    }
    on.exit(unlink(tmp_file), add = TRUE)
    
    parsed <- tryCatch(
      jsonlite::fromJSON(tmp_file, simplifyDataFrame = TRUE),
      error = function(e) NULL
    )
    
    if (!is.data.frame(parsed) || nrow(parsed) == 0) {
      return(tibble())
    }
    
    tibble(
      date  = as.Date(parsed$data, format = "%d/%m/%Y"),
      value = suppressWarnings(as.numeric(parsed$valor))
    )
  })
  
  if (nrow(chunks) == 0) {
    return(tibble())
  }
  
  chunks %>%
    filter(!is.na(value)) %>%
    distinct(date, .keep_all = TRUE) %>%
    transmute(
      source      = "BCB SGS",
      series_id   = as.character(series_id),
      metric_name = metric_name,
      frequency   = frequency,
      country     = "Brazil",
      date        = date,
      year        = as.integer(format(date, "%Y")),
      value       = value
    ) %>%
    arrange(date)
}

fetch_all_bcb_data <- function() {
  pmap_dfr(BCB_SERIES, function(series_id, metric_name, frequency) {
    message(sprintf("  [BCB SGS]    Fetching %-22s (SGS %d)...", metric_name, series_id))
    Sys.sleep(0.25)
    fetch_bcb_series(series_id, metric_name, frequency)
  })
}

# 5. Master Ingestion Orchestrator & Diagnostic Summary
ingest_all_data <- function() {
  message("=== INGESTING LIVE US & BRAZIL INEQUALITY / LABOR SERIES ===")
  wb_raw   <- fetch_all_wb_data()
  fred_raw <- fetch_all_fred_data()
  bcb_raw  <- fetch_all_bcb_data()
  
  list(
    wb   = wb_raw,
    fred = fred_raw,
    bcb  = bcb_raw
  )
}

summarize_ingestion <- function(raw_data) {
  wb_sum <- raw_data$wb %>%
    group_by(source, country, metric_name) %>%
    summarise(
      obs          = n(),
      start_period = as.character(min(year)),
      end_period   = as.character(max(year)),
      latest_value = round(last(value), 2),
      .groups      = "drop"
    )
  
  hf_sum <- bind_rows(raw_data$fred, raw_data$bcb) %>%
    group_by(source, country, metric_name) %>%
    summarise(
      obs          = n(),
      start_period = as.character(min(date)),
      end_period   = as.character(max(date)),
      latest_value = round(last(value), 2),
      .groups      = "drop"
    )
  
  bind_rows(wb_sum, hf_sum)
}

# Execute when sourced directly
raw_data <- ingest_all_data()
ingestion_summary <- summarize_ingestion(raw_data)

cat("\n--- INGESTION VERIFICATION SUMMARY ---\n")
print(as.data.frame(ingestion_summary), row.names = FALSE)