# US–Brazil Macroeconomic Models

A collection of empirical macroeconomics and data science projects comparing monetary policy, interest rates, exchange rates, central bank communications, and distributional labor dynamics between the United States and Brazil. Rather than relying on static classroom datasets, each module pulls primary data directly from official statistical and central bank APIs (**FRED**, **Banco Central do Brasil**, and **World Bank WDI**).

---

## Repository Directory

| Project / Module | Focus | Tools & Data | Status |
| :--- | :--- | :--- | :--- |
| [`fedfunds_selic_regression.py`](./fedfunds_selic_regression.py) | Econometric OLS regression analyzing the relationship and rate transmission between the US Fed Funds rate and Brazil's Selic rate | Python, `statsmodels`, `pandas`, FRED API, BCB SGS API | Completed |
| [`central_bank_sentiment/`](./central_bank_sentiment/) | Bilingual NLP pipeline scoring hawkish/dovish policy tone in FOMC (English) and COPOM (Portuguese) statements against actual rate moves | Python, `BeautifulSoup`, `pandas`, `matplotlib`, Fed & BCB APIs | Completed |
| [`usd_brl_modeling/`](./usd_brl_modeling/) | Modular time-series and machine learning pipeline testing how interest rate differentials, inflation spreads (CPI vs. IPCA), and commodities drive USD/BRL | Python, `scikit-learn`, `statsmodels`, `matplotlib`, FRED & BCB APIs | Completed |
| [`inequality_labor_dynamics/`](./inequality_labor_dynamics/) | Modular comparative R analysis of Gini trajectories, real wage dispersion, and gender labor participation gaps across the US and Brazil | R (`tidyverse`, `ggplot2`, `patchwork`), World Bank WDI, FRED/BLS, BCB/IBGE | Completed |

---

## Completed Projects

### 1. US–Brazil Policy Rate Regression (`fedfunds_selic_regression.py`)
Pulls historical benchmark interest rate series from FRED and Banco Central do Brasil's SGS API to evaluate how closely Brazilian monetary policy tracks US rate cycles. The script automates API ingestion, aligns time-series frequencies, and runs Ordinary Least Squares (OLS) diagnostics to quantify rate pass-through and spread behavior.

### 2. Bilingual Central Bank Sentiment Analysis ([`central_bank_sentiment/`](./central_bank_sentiment/))
Scores 40 recent policy releases—20 FOMC statements in English and 20 COPOM communiqués in Portuguese—using parallel domain lexicons rather than machine translation. Normalizing keyword counts onto a `[-1, +1]` scale shows strong alignment between statement tone and subsequent rate decisions (`r = 0.702` for COPOM and `r = 0.483` for FOMC).

![FOMC vs. COPOM Sentiment Chart](./central_bank_sentiment/fomc_copom_sentiment_chart.png)

* **Full write-up & takeaways:** [`central_bank_sentiment/README.md`](./central_bank_sentiment/README.md)
* **Source code & outputs:** [`fomc_copom_sentiment.py`](./central_bank_sentiment/fomc_copom_sentiment.py) | [`fomc_copom_sentiment_data.csv`](./central_bank_sentiment/fomc_copom_sentiment_data.csv)

### 3. USD/BRL Exchange Rate Modeling & Walk-Forward ML Backtest ([`usd_brl_modeling/`](./usd_brl_modeling/))
A modular econometric and machine learning pipeline modeling monthly USD/BRL exchange rate movements (2015–2026) using live multi-source data from FRED and Banco Central do Brasil. The pipeline enforces strict publication-lag discipline to avoid look-ahead bias, runs Augmented Dickey-Fuller (ADF) stationarity tests and Newey–West HAC standard error regressions, and evaluates expanding-window walk-forward ML models (`Ridge`, `Random Forest`, `Gradient Boosting`) against the classic **Meese–Rogoff Random Walk** benchmark.

![USD/BRL Drivers & Forecast Chart](./usd_brl_modeling/usd_brl_drivers_and_forecast.png)

* **Full write-up & takeaways:** [`usd_brl_modeling/README.md`](./usd_brl_modeling/README.md)
* **Source code & outputs:** [`usd_brl_model.py`](./usd_brl_modeling/usd_brl_model.py) | [`usd_brl_macro_dataset.csv`](./usd_brl_modeling/usd_brl_macro_dataset.csv)

### 4. US–Brazil Income Inequality, Real Wage Dispersion & Labor Participation Dynamics ([`inequality_labor_dynamics/`](./inequality_labor_dynamics/))
A six-module R pipeline (`tidyverse`, `ggplot2`, `patchwork`) examining long-run Gini trajectories, top-to-bottom income shares, indexed real wages (`2012 = 100`), and gender labor force participation gaps across the United States and Brazil (2000–2026). Pooling live series from the World Bank WDI, FRED/BLS, and Banco Central do Brasil (IBGE PNAD Contínua), country-interaction regressions confirm statistically significant slope convergence—led by Brazil's Gini compression (`-0.29 pts/yr`, $p < 0.0001$) and tail income ratio narrowing (`16.2x` to `10.8x`)—while highlighting stronger cyclical unemployment-inequality transmission in Brazil.

![US-Brazil Inequality, Real Wage Dispersion & Labor Participation Dynamics](./inequality_labor_dynamics/us_brazil_inequality_labor_dynamics.png)

* **Full write-up & takeaways:** [`inequality_labor_dynamics/README.md`](./inequality_labor_dynamics/README.md)
* **Source code & outputs:** [`main.R`](./inequality_labor_dynamics/main.R) | [`us_brazil_inequality_labor_panel.csv`](./inequality_labor_dynamics/us_brazil_inequality_labor_panel.csv) | [`us_brazil_econometric_summary.csv`](./inequality_labor_dynamics/us_brazil_econometric_summary.csv)

---

## Data Sources & Stack

* **APIs & Primary Sources:** Federal Reserve Economic Data (FRED / BLS), Federal Reserve FOMC Press Releases, Banco Central do Brasil (BCB SGS Time-Series API, IBGE PNAD Contínua & COPOM Communiqués API), and World Bank World Development Indicators (WDI).
* **Languages & Libraries:** Python (`pandas`, `numpy`, `statsmodels`, `scikit-learn`, `requests`, `beautifulsoup4`, `matplotlib`), R (`tidyverse`, `ggplot2`, `patchwork`, `jsonlite`, `scales`), and SQL.

---

## Running Locally

```bash
git clone [https://github.com/lubsfe/US-Brazil-Macro-Models.git](https://github.com/lubsfe/US-Brazil-Macro-Models.git)
cd US-Brazil-Macro-Models

# Python pipelines
pip install pandas numpy statsmodels scikit-learn requests beautifulsoup4 matplotlib

# R pipeline (Project 3B)
Rscript inequality_labor_dynamics/main.R