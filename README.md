# US–Brazil Macroeconomic Models

A collection of empirical macroeconomics, econometrics, and data engineering projects comparing monetary policy, interest rates, exchange rates, labor markets, and central bank communications between the **United States** and **Brazil**. Rather than relying on static classroom datasets, every module in this repository pulls primary data directly from official central bank and statistical APIs (**Federal Reserve FRED**, **Banco Central do Brasil SGS/COPOM**, and the **World Bank WDI**).

---

## Repository Directory

| Project / Module | Focus | Tools & Data | Status |
| :--- | :--- | :--- | :--- |
| [`policy_rate_transmission/`](./policy_rate_transmission/) | Modular econometric pipeline analyzing US–Brazil policy rate pass-through, Newey–West HAC regressions, and lead–lag timing | Python, `statsmodels`, `scipy`, `pandas`, `matplotlib`, FRED & BCB SGS APIs | Completed |
| [`central_bank_sentiment/`](./central_bank_sentiment/) | Bilingual NLP pipeline scoring hawkish/dovish policy tone in FOMC (English) and COPOM (Portuguese) statements against actual rate moves | Python, `BeautifulSoup`, `pandas`, `matplotlib`, Fed & BCB APIs | Completed |
| [`usd_brl_modeling/`](./usd_brl_modeling/) | Modular time-series and machine learning pipeline testing how interest rate differentials, inflation spreads (CPI vs. IPCA), and commodities drive USD/BRL | Python, `scikit-learn`, `statsmodels`, `matplotlib`, FRED & BCB APIs | Completed |
| [`inequality_labor_dynamics/`](./inequality_labor_dynamics/) | Modular comparative R analysis of Gini trajectories, tail income dispersion, gender labor participation gaps, and indexed quarterly real wages across the US and Brazil | R (`tidyverse`, `ggplot2`, `patchwork`), World Bank, FRED, BCB/IBGE | Completed |
| [`macro_sql_warehouse/`](./macro_sql_warehouse/) | Cross-border macroeconomic SQLite data warehouse with an idempotent Python ETL pipeline and standalone analytical SQL queries using CTEs and window functions | SQLite, SQL, Python, `pandas`, `matplotlib`, FRED, BCB SGS & World Bank WDI | Completed |

---

## Completed Projects

### 1. US–Brazil Policy Rate Transmission & Lead–Lag Dynamics ([`policy_rate_transmission/`](./policy_rate_transmission/))
A modular econometric pipeline (`config.py`, `data_ingestion.py`, `econometrics.py`, `visualization.py`, `main.py`) evaluating benchmark interest rate co-movement, spread stationarity, and policy timing between the US Federal Funds rate (`FRED:FEDFUNDS`) and Brazil's annualized effective Selic rate (`BCB SGS:4189`) from 2015 to present. Augmented Dickey–Fuller tests, Newey–West HAC regressions, and $\pm 6$-month cross-correlations show strong long-run level co-movement ($\beta = 0.90$, $p = 0.0072$) around a `+8.02 pp` mean spread, while monthly rate adjustments reflect COPOM policy inertia ($\Delta \text{Selic}_{t-1} = 0.79$, $R^2 = 0.62$) and preemptive Brazilian rate cycles leading the Fed by 3–6 months ($r = 0.36$ at $k = -6\text{m}$).

![US-Brazil Policy Rate Transmission Chart](./policy_rate_transmission/fedfunds_selic_transmission.png)

* **Full write-up & takeaways:** [`policy_rate_transmission/README.md`](./policy_rate_transmission/README.md)
* **Source code & outputs:** [`main.py`](./policy_rate_transmission/main.py) | [`fedfunds_selic_dataset.csv`](./policy_rate_transmission/fedfunds_selic_dataset.csv)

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

### 4. US–Brazil Income Inequality & Labor Dynamics ([`inequality_labor_dynamics/`](./inequality_labor_dynamics/))
A modular R pipeline (`01_config.R` through `05_visualization.R` orchestrated by `main.R`) comparing long-run income inequality, tail income concentration, gender labor force participation gaps, and synchronized quarterly real wage trajectories (2012 Q1 = 100) across the United States and Brazil using live World Bank WDI, FRED/BLS, and BCB/IBGE PNAD Contínua data.

![US-Brazil Inequality & Labor Dynamics Chart](./inequality_labor_dynamics/us_brazil_inequality_labor_dynamics.png)

* **Full write-up & takeaways:** [`inequality_labor_dynamics/README.md`](./inequality_labor_dynamics/README.md)
* **Source code & outputs:** [`main.R`](./inequality_labor_dynamics/main.R) | [`us_brazil_inequality_labor_panel.csv`](./inequality_labor_dynamics/us_brazil_inequality_labor_panel.csv) | [`us_brazil_econometric_summary.csv`](./inequality_labor_dynamics/us_brazil_econometric_summary.csv)

### 5. Cross-Border Macroeconomic SQL Data Warehouse & ETL Pipeline ([`macro_sql_warehouse/`](./macro_sql_warehouse/))
A normalized SQLite data warehouse (`schema.sql`) and modular Python ETL pipeline (`config.py`, `extractors.py`, `warehouse_loader.py`, `analytics_runner.py`, `main.py`) ingesting 26,195 live observations across 16 indicators from FRED, Banco Central do Brasil (BCB SGS), and World Bank WDI. Standalone analytical SQL queries (`analytical_queries.sql`) leverage CTEs and window functions (`LAG`, `AVG() OVER`, `MAX() OVER`, `RANK() OVER`, `NTILE`, `FIRST_VALUE`) to track ex-post real policy rates, real carry spreads, rolling FX volatility across VIX regimes, labor market convergence, and structural inequality trends.

![US-Brazil Macroeconomic Warehouse Dashboard](./macro_sql_warehouse/outputs/us_brazil_macro_warehouse_dashboard.png)

* **Full write-up & takeaways:** [`macro_sql_warehouse/README.md`](./macro_sql_warehouse/README.md)
* **Warehouse & SQL suite:** [`schema.sql`](./macro_sql_warehouse/schema.sql) | [`analytical_queries.sql`](./macro_sql_warehouse/analytical_queries.sql) | [`macro_warehouse.db`](./macro_sql_warehouse/macro_warehouse.db) | [`main.py`](./macro_sql_warehouse/main.py)

---

## Data Sources & Stack

* **APIs & Primary Sources:** Federal Reserve Economic Data (FRED), Federal Reserve FOMC Press Releases, Banco Central do Brasil (BCB SGS Time-Series API & COPOM Communiqués API), and World Bank World Development Indicators (WDI API).
* **Languages & Libraries:** Python (`pandas`, `numpy`, `statsmodels`, `scikit-learn`, `requests`, `beautifulsoup4`, `matplotlib`), R (`tidyverse`, `ggplot2`, `patchwork`, `jsonlite`, `scales`), and SQL (`SQLite` DDL, views, CTEs, and window functions).

---

## Running Locally

```bash
git clone [https://github.com/lubsfe/US-Brazil-Macro-Models.git](https://github.com/lubsfe/US-Brazil-Macro-Models.git)
cd US-Brazil-Macro-Models
pip install pandas numpy statsmodels scikit-learn requests beautifulsoup4 matplotlib