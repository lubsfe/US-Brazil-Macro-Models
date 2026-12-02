# US–Brazil Income Inequality, Real Wage Dispersion & Labor Participation Dynamics

A modular, reproducible R econometric and data engineering pipeline (`tidyverse`, `ggplot2`, `patchwork`) examining long-run income inequality, tail income dispersion, real wage trajectories, and gender labor force participation gaps across the **United States** and **Brazil** (2000–2026). Rather than relying on static pre-cleaned CSVs, the pipeline ingests live data directly from the **World Bank WDI**, **Federal Reserve Economic Data (FRED / BLS)**, and **Banco Central do Brasil (BCB SGS / IBGE PNAD Contínua)** APIs.

------------------------------------------------------------------------

## 1. Research Motivation

The United States and Brazil represent two of the Western Hemisphere's largest economies, yet they have followed sharply contrasting distributional paths over the past quarter-century. While the United States has experienced stagnant-to-rising income concentration alongside persistent structural gaps in real wage growth relative to productivity, Brazil entered the 2000s with one of the world's highest Gini coefficients and underwent major institutional shifts—including real minimum-wage indexing, conditional cash transfers, commodity-driven formalization, and subsequent macroeconomic recessions.

I built this project to test three empirical questions side by side: 1. **Secular Convergence vs. Divergence:** Have Brazil and the United States statistically converged in overall Gini inequality and top-to-bottom income shares since 2000, or do structural level gaps remain entrenched? 2. **Real Purchasing-Power Trajectories:** Once indexed to a common baseline (`2012 = 100`), how have median/average real wages evolved across both labor markets through commodity cycles, recessions, and post-pandemic inflation? 3. **Labor Market & Demographic Transmission:** How rapidly are gender labor force participation gaps closing in both countries, and how strongly do cyclical unemployment shocks transmit into income inequality under different levels of labor market informality?

------------------------------------------------------------------------

## 2. Engineering & Econometric Architecture

Many empirical student scripts bundle data downloads, transformations, regressions, and plotting into a single monolithic file tied to hardcoded local paths. This project was architected like a production analytical pipeline:

- **Single-Responsibility Modular Design:** Separated into six decoupled R modules (`01_config.R` through `05_visualization.R`, orchestrated end to end by `main.R`) so data ingestion, feature engineering, econometric estimation, and `ggplot2` rendering can be maintained and tested independently.
- **Live Multi-Source API Ingestion (`02_data_ingestion.R`):** Pulls 13 distinct macroeconomic and demographic series across three official statistical institutions with zero API keys required—incorporating automatic retry/backoff handlers, 8-year date chunking for BCB SGS endpoints, and native `libcurl` streaming for FRED CSV endpoints.
- **Cross-Border Frequency Harmonization (`03_data_cleaning.R`):** Aligns annual World Bank/ILO harmonized indicators (`2000–Present`) with quarterly US median real weekly earnings (`FRED: LES1252881600Q`) and monthly Brazilian real earnings (`BCB SGS 24381` / IBGE PNAD Contínua), explicitly accounting for PNAD Contínua's March 2012 inception so base-period indexing (`2012 Q1 = 100`) remains exact.
- **Formal Convergence & Regime Econometrics (`04_econometric_analysis.R`):** Pairs country-specific secular trend OLS models with pooled country-interaction regressions ($\text{Metric}_{i,t} = \beta_0 + \beta_1 \text{Brazil}_i + \beta_2 (t - 2012) + \beta_3 [\text{Brazil}_i \times (t - 2012)] + \varepsilon_{i,t}$) to test slope convergence formally alongside macro-institutional regime averages.

------------------------------------------------------------------------

## 3. Data Sources & Engineered Indicators

| Dimension | Source & Series ID | Frequency | Economic Role & Derived Metrics |
|:---|:---|:---|:---|
| **Overall Inequality** | World Bank WDI `SI.POV.GINI` | Annual | Disposable/consumption Gini index (`0–100` scale) |
| **Tail Income Shares** | World Bank WDI `SI.DST.10TH.10`, `SI.DST.FRST.20` | Annual | Top 10% and Bottom 20% income shares; derived **Top 10% / Bottom 20% Ratio** and Middle 70% share |
| **Gender Labor Gaps** | World Bank / ILO `SL.TLF.CACT.FE.ZS`, `SL.TLF.CACT.MA.ZS` & FRED BLS `LNS11300001/2` | Annual & Monthly | Derived **Gender LFPR Gap** ($\text{Male} - \text{Female}$ in percentage points) and female-to-male participation ratio |
| **US Real Wages** | FRED / BLS `LES1252881600Q` | Quarterly | Median usual weekly real earnings (1982–84 CPI-adjusted USD), rebased to `2012 = 100` |
| **Brazil Real Wages** | BCB SGS `24381` (IBGE PNAD Contínua) | Monthly | Average real monthly labor income (deflated BRL), aggregated to quarterly/annual and rebased to `2012 = 100` |
| **Labor Slack** | World Bank `SL.UEM.TOTL.ZS` & BCB SGS `24369` | Annual & Monthly | National unemployment rates used to test cyclical inequality transmission |

------------------------------------------------------------------------

## 4. Empirical Findings

### A. Secular Trends & Cross-Country Convergence Tests

Estimating linear time trends and pooled country-interaction models centered at `2012` confirms statistically significant structural convergence across all primary inequality and participation metrics:

| Indicator | US Annual Slope ($p$-value) | Brazil Annual Slope ($p$-value) | Brazil Gap at 2012 ($\beta_1$) | Interaction Slope $\beta_3$ ($t$-stat, $p$-value) | Trajectory |
|:---|:--:|:--:|:--:|:--:|:---|
| **Gini Coefficient (0–100)** | $+0.0341$ ($0.0517$) | $-0.2913$ ($<0.0001$) | $+12.922$ | $-0.3254$ ($t = -8.47$, $p < 0.0001$) | **Converging** |
| **Top 10% / Bottom 20% Ratio** | $+0.0058$ ($0.4274$) | $-0.2792$ ($<0.0001$) | $+7.697$ | $-0.2850$ ($t = -7.46$, $p < 0.0001$) | **Converging** |
| **Gender LFPR Gap (pp)** | $-0.1620$ ($<0.0001$) | $-0.2521$ ($<0.0001$) | $+9.626$ | $-0.0900$ ($t = -3.20$, $p = 0.0024$) | **Converging** |
| **Real Wage Index (`2012 = 100`)** | $+0.4823$ ($<0.0001$) | $+0.9116$ ($0.0014$) | $-0.386$ | $+0.4293$ ($t = +2.15$, $p = 0.0381$) | **BR Outpacing** |

### B. Macro-Institutional Regime Comparison (2000–Present)

Grouping the panel into four structural macroeconomic regimes illustrates how domestic policy and external shocks shaped distributional outcomes:

| Macro-Institutional Regime | Brazil Gini | US Gini | Brazil Top 10% / Bot 20% | US Top 10% / Bot 20% | Brazil Gender Gap | US Gender Gap |
|:---|:--:|:--:|:--:|:--:|:--:|:--:|
| **1. 2000–2007** *(Commodity Boom / Pre-GFC)* | `56.77` | `40.81` | `16.21x` | `5.79x` | `24.59 pp` | `14.44 pp` |
| **2. 2008–2013** *(GFC & BR Inclusion Peak)* | `53.34` | `40.92` | `12.70x` | `5.74x` | `22.94 pp` | `12.83 pp` |
| **3. 2014–2019** *(BR Recession / US Expansion)* | `53.02` | `41.60` | `12.64x` | `5.95x` | `21.38 pp` | `12.41 pp` |
| **4. 2020–Present** *(COVID & Post-Pandemic)* | `51.08` | `41.00` | `10.75x` | `5.72x` | `20.15 pp` | `11.23 pp` |

### C. Cyclical Labor Market & Inequality Transmission

Controlling for secular time trends and female participation, within-country regressions show a sharp structural contrast in how labor market slack affects income distribution: \* **Brazil (**$R^2 = 0.8153$): A $+1.0\text{ pp}$ increase in unemployment is associated with a $+0.2318$-point increase in the Gini coefficient ($p = 0.0534$), reflecting how recessions disproportionately displace informal and lower-decile workers without formal severance buffers. \* **United States (**$R^2 = 0.3114$): Unemployment shows no statistically significant positive link to annual Gini dispersion ($\beta = -0.1092$, $p = 0.1170$), consistent with formal wage rigidity and countercyclical fiscal transfers dampening short-run Gini swings.

![US-Brazil Inequality, Real Wage Dispersion & Labor Participation Dynamics](./us_brazil_inequality_labor_dynamics.png)

------------------------------------------------------------------------

## 5. What I Learned (Economics & Data Science Takeaways)

1.  **Slope Convergence Does Not Mean Level Parity:** Running formal interaction tests showed statistically significant convergence across every distributional indicator, yet examining the regime tables alongside the regression slopes kept the economic interpretation grounded. Even after compressing its Gini by nearly 6 points and cutting its top-to-bottom income ratio from `16.2x` to `10.8x`, Brazil's inequality (`51.08`) and gender participation gap (`20.15 pp`) remain substantially wider than US levels (`41.00` and `11.23 pp`).
2.  **Institutional Context Surfaces Directly in Raw Time Series:** Aligning quarterly US earnings with monthly Brazilian PNAD Contínua earnings (`Panel D`) immediately revealed sharp Q4 spikes in Brazil's real wage series every single year. Rather than treating those spikes as data anomalies to smooth away, recognizing them as Brazil's mandatory year-end *13º salário* (13th-month wage) bonus highlighted why domain knowledge is essential before applying seasonal adjustments or frequency aggregations.
3.  **Labor Market Informality Amplifies Distributional Cyclicality:** Comparing the within-country labor transmission models underscored how labor market institutions mediate macroeconomic shocks. In Brazil, the 2014–2016 recession stalled over a decade of Gini compression (holding the average at `53.02`), whereas emergency fiscal transfers in 2020 temporarily compressed dispersion before labor market normalization resumed.
4.  **Modular R Architecture Scales Cleanly:** Structuring the R codebase into discrete ingestion, cleaning, modeling, and visualization scripts—rather than one long script—made debugging API edge cases (such as PNAD Contínua's March 2012 start date and `patchwork` legend alignment) fast and isolated, while keeping full end-to-end execution under 21 seconds.

------------------------------------------------------------------------

## 6. Repository Structure & Usage

\`\`\`text inequality_labor_dynamics/ ├── inequality_labor_dynamics.Rproj \# RStudio Project configuration ├── 01_config.R \# Package bootstrapper, API registries & ggplot2 theme ├── 02_data_ingestion.R \# Live World Bank, FRED & BCB SGS API fetchers ├── 03_data_cleaning.R \# Panel alignment, real wage indexing & feature engineering ├── 04_econometric_analysis.R \# Secular trend, interaction convergence & regime regressions ├── 05_visualization.R \# 4-panel ggplot2/patchwork chart & CSV exports ├── main.R \# End-to-end pipeline orchestrator (\~21s runtime) ├── us_brazil_inequality_labor_dynamics.png \# Exported 300-DPI 4-panel comparative dashboard ├── us_brazil_inequality_labor_panel.csv \# Exported country-year panel (52 rows x 23 cols) ├── us_brazil_econometric_summary.csv \# Exported convergence interaction regression table └── README.md \# Project methodology, empirical results & takeaways
