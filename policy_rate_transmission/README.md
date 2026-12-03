# US–Brazil Policy Rate Transmission & Lead–Lag Dynamics

An econometric time-series pipeline examining interest rate pass-through, nominal carry spreads, and monetary policy timing between the **Federal Reserve** and **Banco Central do Brasil (COPOM)** from `2015-01` to `2026-11`. Built on live official feeds from **FRED** and the **BCB SGS** REST API.

![US-Brazil Policy Rate Transmission Chart](./fedfunds_selic_transmission.png)

---

## 1. Objective & Empirical Questions

In textbook open-economy macroeconomics, emerging-market central banks often adjust domestic policy rates in response to US Federal Reserve tightening and easing cycles to stabilize capital flows and exchange rate pass-through. However, Brazil's inflation-targeting regime (`COPOM`) also responds preemptively to domestic fiscal and inflation shocks. This module tests three empirical questions:

1. **Level Co-Movement vs. Stationarity:** Do US Fed Funds and Brazilian Selic rate levels share a stable linear pass-through relationship, and is their nominal policy spread stationary?
2. **Short-Run Dynamic Transmission:** Once persistent rate levels are differenced into monthly rate changes ($\Delta r_t$), how much of COPOM's monthly adjustment reflects contemporaneous or lagged FOMC moves versus domestic policy inertia ($\Delta \text{Selic}_{t-1}$)?
3. **Asymmetric Lead–Lag Timing:** Across a $\pm 6$-month cross-correlation window, does COPOM follow the Federal Reserve or move ahead of US tightening and easing cycles?

---

## 2. Live API Data Pipeline & Unit Alignment

Rather than mixing unannualized daily percentages with monthly averages, `data_ingestion.py` pulls both series directly in **annualized `% p.a.`** terms and aligns them to month-start (`YYYY-MM-01`) timestamps (`143` overlapping months):

| Series / Variable | Source & Endpoint ID | Unit & Construction |
| :--- | :--- | :--- |
| **US Effective Federal Funds Rate (`fed_funds_rate`)** | FRED `FEDFUNDS` | Annualized monthly effective rate (`% p.a.`) |
| **Brazil Effective Selic Rate (`selic_rate`)** | BCB SGS `4189` | Annualized monthly effective Selic rate (`% p.a.`), fetched in 8-year chunks |
| **Nominal Policy Spread (`rate_spread`)** | Derived | $\text{Selic}_t - \text{FedFunds}_t$ (percentage points; sample mean `+8.02 pp`) |
| **Monthly Rate Changes (`delta_*`)** | Derived | First differences $\Delta r_t = r_t - r_{t-1}$ (`pp/month`) |

---

## 3. Empirical Results

### Stationarity Diagnostics (Augmented Dickey–Fuller Tests)
* **Persistent Policy Levels:** Raw `fed_funds_rate` ($\text{ADF} = -1.7129$, $p = 0.4245$) and `selic_rate` ($\text{ADF} = -2.0825$, $p = 0.2516$) fail to reject the unit-root null, confirming that unadjusted level regressions reflect multi-year policy cycles rather than independent monthly observations.
* **Mean-Reverting Spread & Stationary Changes:** Monthly first differences $\Delta \text{FedFunds}_t$ ($p = 0.0175$) and $\Delta \text{Selic}_t$ ($p = 0.0068$) are stationary at the $5\%$ level, and the nominal `rate_spread` rejects a unit root at the $5\%$ boundary ($\text{ADF} = -2.8742$, $p = 0.0484$).

### Newey–West HAC Regressions (`maxlags=4`)

| Specification | Dependent Variable | Key Regressors | Coef. | HAC Std. Err. | $t$-stat | $p$-value | Model Fit |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Model 1 (Levels)** | $\text{Selic}_t$ | Intercept ($\alpha$) | `8.2291` | `1.2765` | `6.45` | `0.0000` | $N = 143$, $R^2 = 0.1686$, $F = 7.21$ ($p = 0.0081$) |
| **Model 1 (Levels)** | $\text{Selic}_t$ | $\text{FedFunds}_t$ | `0.9037` | `0.3365` | `2.69` | `0.0072` | — |
| **Model 2 (Differences)** | $\Delta \text{Selic}_t$ | $\Delta \text{FedFunds}_t$ | `0.0481` | `0.1465` | `0.33` | `0.7427` | $N = 141$, $R^2 = 0.6235$, $F = 104.44$ ($p < 0.0001$) |
| **Model 2 (Differences)** | $\Delta \text{Selic}_t$ | $\Delta \text{FedFunds}_{t-1}$ | `-0.0508` | `0.1785` | `-0.29` | `0.7758` | — |
| **Model 2 (Differences)** | $\Delta \text{Selic}_t$ | $\Delta \text{Selic}_{t-1}$ (Inertia) | `0.7872` | `0.0495` | `15.90` | `0.0000` | — |

### Lead–Lag Cross-Correlation Profile: $\text{Corr}(\Delta \text{FedFunds}_t, \Delta \text{Selic}_{t+k})$
* **COPOM Leads FOMC by 3–6 Months:** Cross-correlations are statistically significant exclusively at negative lags where Selic adjustments precede Fed Funds moves: $r = 0.2445$ at $k = -3\text{m}$ ($p = 0.0037$), $r = 0.2562$ at $k = -4\text{m}$ ($p = 0.0024$), $r = 0.3281$ at $k = -5\text{m}$ ($p = 0.0001$), and $r = 0.3613$ at $k = -6\text{m}$ ($p < 0.0001$).
* **Zero Lagged Pass-Through from FOMC to Selic ($k \ge 0$):** Contemporaneous ($k = 0$, $r = 0.0892$, $p = 0.2911$) and positive lags ($k = +1$ to $+6\text{m}$) are statistically indistinguishable from zero.

---

## 4. Key Takeaways

1. **Level Co-Movement Masks Short-Run Policy Autonomy:** Across full rate cycles, the Selic rate moves nearly one-for-one with the Fed Funds rate ($\beta = 0.9037$, $p = 0.0072$) around an average `+8.02 pp` nominal spread. Month-to-month, however, COPOM moves are governed by gradual smoothing ($\Delta \text{Selic}_{t-1} = 0.7872$, $R^2 = 0.6235$) rather than mechanical reactions to FOMC meetings.
2. **Preemptive Emerging-Market Monetary Policy:** The positive correlation at $k = -3$ to $-6$ months reflects Brazil's aggressive early tightening cycle starting in March 2021—a full year ahead of the Federal Reserve's March 2022 liftoff—as well as earlier easing pivots once real rates turned restrictive.

---

## 5. Modular Architecture & Usage

```text
policy_rate_transmission/
├── config.py                        # Date window, keyless FRED/BCB endpoints & lag settings
├── data_ingestion.py                  # Direct FRED CSV & chunked BCB SGS JSON fetchers
├── econometrics.py                    # ADF stationarity, Newey-West HAC & lead-lag tests
├── visualization.py                   # CSV export & 3-panel diagnostic figure rendering
├── main.py                            # End-to-end pipeline orchestrator
├── fedfunds_selic_dataset.csv         # Exported 143-month panel (2015–present)
├── fedfunds_selic_transmission.png    # 3-panel policy transmission diagnostic chart
└── README.md                          # Methodology and empirical findings