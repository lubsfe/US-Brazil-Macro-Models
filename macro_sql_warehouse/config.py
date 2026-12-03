"""
config.py
Centralized paths, date parameters, and dimension/indicator registries
for the US-Brazil Cross-Border Macroeconomic SQLite Warehouse.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Repository-Aware File Paths
# ---------------------------------------------------------------------------

PROJECT_DIR: Path = Path(__file__).resolve().parent
SCHEMA_PATH: Path = PROJECT_DIR / "schema.sql"
QUERIES_PATH: Path = PROJECT_DIR / "analytical_queries.sql"
DB_PATH: Path = PROJECT_DIR / "macro_warehouse.db"
OUTPUT_DIR: Path = PROJECT_DIR / "outputs"

# ---------------------------------------------------------------------------
# 2. Sample Window & HTTP Retry Parameters
# ---------------------------------------------------------------------------

DEFAULT_START_DATE: str = "2010-01-01"
DEFAULT_END_DATE: str = date.today().isoformat()
BCB_CHUNK_YEARS: int = 8
HTTP_MAX_RETRIES: int = 4
HTTP_BACKOFF_SECONDS: float = 1.5

# ---------------------------------------------------------------------------
# 3. Typed Dimension Metadata Structures (Aligned with schema.sql)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CountryMeta:
    country_iso3: str
    country_iso2: str
    country_name: str
    region: str
    currency_code: str
    central_bank: str
    statistics_agency: str


@dataclass(frozen=True)
class SourceMeta:
    source_id: str
    source_name: str
    base_url: str
    country_scope: str


@dataclass(frozen=True)
class IndicatorMeta:
    indicator_key: str
    source_id: str
    native_series_id: str
    country_iso3: str
    indicator_name: str
    category: str
    frequency: str  # 'D', 'M', 'Q', or 'A'
    unit: str
    transformation_note: str


# ---------------------------------------------------------------------------
# 4. Dimension Seed Registries
# ---------------------------------------------------------------------------

COUNTRIES: tuple[CountryMeta, ...] = (
    CountryMeta(
        country_iso3="USA",
        country_iso2="US",
        country_name="United States",
        region="North America",
        currency_code="USD",
        central_bank="Federal Reserve System",
        statistics_agency="BLS / BEA",
    ),
    CountryMeta(
        country_iso3="BRA",
        country_iso2="BR",
        country_name="Brazil",
        region="Latin America & Caribbean",
        currency_code="BRL",
        central_bank="Banco Central do Brasil",
        statistics_agency="IBGE",
    ),
)

SOURCES: tuple[SourceMeta, ...] = (
    SourceMeta(
        source_id="FRED",
        source_name="Federal Reserve Economic Data (FRED)",
        base_url="https://fred.stlouisfed.org/graph/fredgraph.csv",
        country_scope="USA / Global",
    ),
    SourceMeta(
        source_id="BCB_SGS",
        source_name="Banco Central do Brasil - SGS",
        base_url="https://api.bcb.gov.br/dados/serie",
        country_scope="BRA",
    ),
    SourceMeta(
        source_id="WB_WDI",
        source_name="World Bank - World Development Indicators",
        base_url="https://api.worldbank.org/v2",
        country_scope="USA & BRA",
    ),
)

INDICATORS: tuple[IndicatorMeta, ...] = (
    # --- FRED Series (US Monetary, Inflation, Labor, FX & Global Risk/Commodities) ---
    IndicatorMeta(
        indicator_key="US_FED_FUNDS",
        source_id="FRED",
        native_series_id="DFF",
        country_iso3="USA",
        indicator_name="US Effective Federal Funds Rate",
        category="monetary_policy",
        frequency="D",
        unit="Percent per annum",
        transformation_note="Daily effective overnight rate",
    ),
    IndicatorMeta(
        indicator_key="US_CPI_INDEX",
        source_id="FRED",
        native_series_id="CPIAUCSL",
        country_iso3="USA",
        indicator_name="US Consumer Price Index (All Urban Consumers)",
        category="inflation",
        frequency="M",
        unit="Index 1982-1984=100",
        transformation_note="Seasonally adjusted monthly index; YoY inflation derived in SQL",
    ),
    IndicatorMeta(
        indicator_key="US_UNEMPLOYMENT",
        source_id="FRED",
        native_series_id="UNRATE",
        country_iso3="USA",
        indicator_name="US Civilian Unemployment Rate",
        category="labor_market",
        frequency="M",
        unit="Percent",
        transformation_note="Seasonally adjusted monthly unemployment rate",
    ),
    IndicatorMeta(
        indicator_key="USD_BRL_SPOT",
        source_id="FRED",
        native_series_id="DEXBZUS",
        country_iso3="BRA",
        indicator_name="Brazilian Reais to One US Dollar Spot Exchange Rate",
        category="exchange_rate",
        frequency="D",
        unit="BRL per USD",
        transformation_note="Federal Reserve H.10 noon buying rate in NYC",
    ),
    IndicatorMeta(
        indicator_key="GLOBAL_VIX",
        source_id="FRED",
        native_series_id="VIXCLS",
        country_iso3="USA",
        indicator_name="CBOE Volatility Index (VIX)",
        category="financial_risk",
        frequency="D",
        unit="Index",
        transformation_note="Daily implied equity volatility close",
    ),
    IndicatorMeta(
        indicator_key="GLOBAL_COMMODITIES",
        source_id="FRED",
        native_series_id="PALLFNFINDEXM",
        country_iso3="USA",
        indicator_name="IMF Global Price Index of All Commodities",
        category="commodities",
        frequency="M",
        unit="Index 2016=100",
        transformation_note="Monthly primary commodity benchmark",
    ),
    # --- Banco Central do Brasil (BCB SGS) Series ---
    IndicatorMeta(
        indicator_key="BR_SELIC_TARGET",
        source_id="BCB_SGS",
        native_series_id="432",
        country_iso3="BRA",
        indicator_name="Brazil Selic Target Interest Rate",
        category="monetary_policy",
        frequency="D",
        unit="Percent per annum",
        transformation_note="COPOM target benchmark rate (% p.a.)",
    ),
    IndicatorMeta(
        indicator_key="BR_IPCA_MOM",
        source_id="BCB_SGS",
        native_series_id="433",
        country_iso3="BRA",
        indicator_name="Brazil IPCA Monthly Consumer Inflation",
        category="inflation",
        frequency="M",
        unit="Percent MoM",
        transformation_note="Monthly IPCA variation; 12M compounded YoY derived in SQL",
    ),
    IndicatorMeta(
        indicator_key="BR_PTAX_SELL",
        source_id="BCB_SGS",
        native_series_id="1",
        country_iso3="BRA",
        indicator_name="Brazil PTAX USD/BRL Closing Sell Rate",
        category="exchange_rate",
        frequency="D",
        unit="BRL per USD",
        transformation_note="BCB official daily PTAX sell reference rate",
    ),
    IndicatorMeta(
        indicator_key="BR_UNEMPLOYMENT_PNADC",
        source_id="BCB_SGS",
        native_series_id="24369",
        country_iso3="BRA",
        indicator_name="Brazil PNAD Continua Unemployment Rate",
        category="labor_market",
        frequency="M",
        unit="Percent",
        transformation_note="IBGE moving-quarter unemployment rate (starts 2012)",
    ),
    # --- World Bank WDI Annual Structural Indicators ---
    IndicatorMeta(
        indicator_key="US_GDP_GROWTH_WDI",
        source_id="WB_WDI",
        native_series_id="NY.GDP.MKTP.KD.ZG",
        country_iso3="USA",
        indicator_name="US Real GDP Growth (Annual %)",
        category="macro_growth",
        frequency="A",
        unit="Percent",
        transformation_note="World Bank WDI constant-price annual GDP growth",
    ),
    IndicatorMeta(
        indicator_key="BR_GDP_GROWTH_WDI",
        source_id="WB_WDI",
        native_series_id="NY.GDP.MKTP.KD.ZG",
        country_iso3="BRA",
        indicator_name="Brazil Real GDP Growth (Annual %)",
        category="macro_growth",
        frequency="A",
        unit="Percent",
        transformation_note="World Bank WDI constant-price annual GDP growth",
    ),
    IndicatorMeta(
        indicator_key="US_GINI_WDI",
        source_id="WB_WDI",
        native_series_id="SI.POV.GINI",
        country_iso3="USA",
        indicator_name="US Gini Inequality Index",
        category="inequality",
        frequency="A",
        unit="Index (0-100)",
        transformation_note="World Bank PIP/WDI disposable-income Gini index",
    ),
    IndicatorMeta(
        indicator_key="BR_GINI_WDI",
        source_id="WB_WDI",
        native_series_id="SI.POV.GINI",
        country_iso3="BRA",
        indicator_name="Brazil Gini Inequality Index",
        category="inequality",
        frequency="A",
        unit="Index (0-100)",
        transformation_note="World Bank PIP/WDI household per-capita Gini index",
    ),
    IndicatorMeta(
        indicator_key="US_LFPR_WDI",
        source_id="WB_WDI",
        native_series_id="SL.TLF.CACT.ZS",
        country_iso3="USA",
        indicator_name="US Labor Force Participation Rate (Total %)",
        category="labor_market",
        frequency="A",
        unit="Percent",
        transformation_note="ILO modeled estimate (ages 15+)",
    ),
    IndicatorMeta(
        indicator_key="BR_LFPR_WDI",
        source_id="WB_WDI",
        native_series_id="SL.TLF.CACT.ZS",
        country_iso3="BRA",
        indicator_name="Brazil Labor Force Participation Rate (Total %)",
        category="labor_market",
        frequency="A",
        unit="Percent",
        transformation_note="ILO modeled estimate (ages 15+)",
    ),
)


if __name__ == "__main__":
    print(f"Project dir : {PROJECT_DIR}")
    print(f"Schema exists: {SCHEMA_PATH.exists()} ({SCHEMA_PATH.name})")
    print(f"Countries   : {len(COUNTRIES)}")
    print(f"Sources     : {len(SOURCES)}")
    print(f"Indicators  : {len(INDICATORS)}")