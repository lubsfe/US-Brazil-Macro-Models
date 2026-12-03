from __future__ import annotations

import time
from datetime import datetime

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from policy_rate_transmission.config import (
        BCB_SGS_BASE_URL,
        DEFAULT_START_DATE,
        FRED_CSV_BASE_URL,
        SERIES_REGISTRY,
    )
except ImportError:
    from config import (
        BCB_SGS_BASE_URL,
        DEFAULT_START_DATE,
        FRED_CSV_BASE_URL,
        SERIES_REGISTRY,
    )


def _build_retrying_session(max_retries: int = 5, backoff_factor: float = 1.5) -> requests.Session:
    """Creates an HTTP session with exponential backoff for BCB SGS gateway hiccups."""
    retry_strategy = Retry(
        total=max_retries,
        connect=max_retries,
        read=max_retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) US-Brazil-Macro-Models",
            "Accept": "application/json",
        }
    )
    return session


def fetch_fred_monthly_series(
        series_id: str,
        value_col: str,
        start_date: str = DEFAULT_START_DATE,
        max_retries: int = 4,
) -> pd.DataFrame:
    """Fetches a FRED series via direct CSV stream (avoiding persistent socket resets)."""
    url = f"{FRED_CSV_BASE_URL}?id={series_id}"
    last_err: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            df = pd.read_csv(url, na_values=["", "NA", "."])
            df = df.iloc[:, :2].copy()
            df.columns = ["date", value_col]
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df[value_col] = pd.to_numeric(df[value_col], errors="coerce")

            df = (
                df.dropna(subset=["date", value_col])
                .loc[lambda d: d["date"] >= pd.to_datetime(start_date)]
                .assign(date=lambda d: d["date"].dt.to_period("M").dt.to_timestamp())
                .drop_duplicates(subset=["date"], keep="last")
                .sort_values("date")
                .reset_index(drop=True)
            )
            return df
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < max_retries:
                time.sleep(1.5 * attempt)

    raise RuntimeError(f"Failed to fetch FRED series {series_id}: {last_err}")


def fetch_bcb_monthly_series(
        series_id: int,
        value_col: str,
        start_date: str = DEFAULT_START_DATE,
        end_date: str | None = None,
        session: requests.Session | None = None,
) -> pd.DataFrame:
    """Fetches a BCB SGS series in <=8-year windows with automatic gateway retries."""
    http = session or _build_retrying_session()
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date) if end_date else pd.Timestamp(datetime.today().date())

    records: list[dict] = []
    chunk_start = start_dt

    while chunk_start <= end_dt:
        chunk_end = min(chunk_start + pd.DateOffset(years=8) - pd.Timedelta(days=1), end_dt)
        url = (
            f"{BCB_SGS_BASE_URL.format(series_id=series_id)}"
            f"?formato=json"
            f"&dataInicial={chunk_start.strftime('%d/%m/%Y')}"
            f"&dataFinal={chunk_end.strftime('%d/%m/%Y')}"
        )
        resp = http.get(url, timeout=25)
        resp.raise_for_status()
        payload = resp.json()
        if isinstance(payload, list):
            records.extend(payload)

        chunk_start = chunk_end + pd.Timedelta(days=1)
        time.sleep(0.25)

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["data"], format="%d/%m/%Y", errors="coerce")
    df[value_col] = pd.to_numeric(df["valor"], errors="coerce")

    df = (
        df[["date", value_col]]
        .dropna(subset=["date", value_col])
        .assign(date=lambda d: d["date"].dt.to_period("M").dt.to_timestamp())
        .drop_duplicates(subset=["date"], keep="last")
        .sort_values("date")
        .reset_index(drop=True)
    )
    return df


def build_aligned_policy_panel(start_date: str = DEFAULT_START_DATE) -> pd.DataFrame:
    """Ingests Fed Funds and annualized Selic rates, aligns dates, and computes spreads/changes."""
    fed_meta = SERIES_REGISTRY["fed_funds_rate"]
    selic_meta = SERIES_REGISTRY["selic_rate"]

    print(f"Fetching US Fed Funds Rate   (FRED:{fed_meta['series_id']})...")
    df_fed = fetch_fred_monthly_series(
        series_id=str(fed_meta["series_id"]),
        value_col="fed_funds_rate",
        start_date=start_date,
    )

    print(f"Fetching Brazil Selic Rate   (BCB SGS:{selic_meta['series_id']})...")
    bcb_session = _build_retrying_session()
    df_selic = fetch_bcb_monthly_series(
        series_id=int(selic_meta["series_id"]),
        value_col="selic_rate",
        start_date=start_date,
        session=bcb_session,
    )

    panel = (
        pd.merge(df_fed, df_selic, on="date", how="inner")
        .sort_values("date")
        .set_index("date")
    )

    # Policy spread (percentage points) and monthly first differences
    panel["rate_spread"] = panel["selic_rate"] - panel["fed_funds_rate"]
    panel["delta_fed_funds"] = panel["fed_funds_rate"].diff()
    panel["delta_selic"] = panel["selic_rate"].diff()
    panel["delta_spread"] = panel["rate_spread"].diff()

    return panel


if __name__ == "__main__":
    print("=== STEP 2 SMOKE TEST: POLICY RATE API INGESTION ===")
    policy_df = build_aligned_policy_panel(start_date=DEFAULT_START_DATE)
    print(
        f"\nAligned monthly panel: {len(policy_df)} months "
        f"({policy_df.index.min().strftime('%Y-%m-%d')} to {policy_df.index.max().strftime('%Y-%m-%d')})"
    )
    print("\n--- RECENT POLICY RATE OBSERVATIONS (LAST 6 MONTHS) ---")
    print(policy_df.tail(6).round(4).to_string())