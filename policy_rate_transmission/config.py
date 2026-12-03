from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_START_DATE = "2015-01-01"

# Official central bank endpoints (keyless direct feeds)
FRED_CSV_BASE_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
BCB_SGS_BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados"

SERIES_REGISTRY = {
    "fed_funds_rate": {
        "source": "FRED",
        "series_id": "FEDFUNDS",
        "description": "US Effective Federal Funds Rate (% p.a., monthly)",
    },
    "selic_rate": {
        "source": "BCB_SGS",
        "series_id": 4189,
        "description": "Brazil Effective Selic Rate Annualized (% p.a., monthly)",
    },
}

# Cross-correlation lag window (months): negative = Selic leads Fed Funds; positive = Fed Funds leads Selic
MAX_LAG_MONTHS = 6
ROLLING_WINDOW_MONTHS = 24