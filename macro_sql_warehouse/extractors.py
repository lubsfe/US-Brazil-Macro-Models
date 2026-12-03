"""
extractors.py
Resilient live API extractors for FRED, Banco Central do Brasil (BCB SGS),
and World Bank WDI, normalizing all feeds into the warehouse fact schema.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from macro_sql_warehouse.config import (
        BCB_CHUNK_YEARS,
        DEFAULT_END_DATE,
        DEFAULT_START_DATE,
        HTTP_BACKOFF_SECONDS,
        HTTP_MAX_RETRIES,
        INDICATORS,
        IndicatorMeta,
    )
except ImportError:
    from config import (
        BCB_CHUNK_YEARS,
        DEFAULT_END_DATE,
        DEFAULT_START_DATE,
        HTTP_BACKOFF_SECONDS,
        HTTP_MAX_RETRIES,
        INDICATORS,
        IndicatorMeta,
    )

FACT_COLUMNS: list[str] = [
    "indicator_key",
    "obs_date",
    "obs_year",
    "obs_month",
    "obs_quarter",
    "raw_value",
]


@dataclass
class SourceExtractionResult:
    source_id: str
    series_attempted: int
    series_succeeded: int
    observations: pd.DataFrame
    status: str  # 'SUCCESS', 'PARTIAL', or 'FAILED'
    notes: str


def _build_retrying_session() -> requests.Session:
    """Creates an HTTP session with exponential backoff for BCB SGS and World Bank JSON APIs."""
    retry_strategy = Retry(
        total=HTTP_MAX_RETRIES,
        connect=HTTP_MAX_RETRIES,
        read=HTTP_MAX_RETRIES,
        backoff_factor=HTTP_BACKOFF_SECONDS,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) US-Brazil-Macro-Warehouse",
            "Accept": "application/json",
        }
    )
    return session


def _finalize_fact_frame(df: pd.DataFrame, indicator_key: str) -> pd.DataFrame:
    """Standardizes dates, calendar attributes, types, and deduplication for fact loading."""
    if df.empty:
        return pd.DataFrame(columns=FACT_COLUMNS)

    out = df.copy()
    dt = pd.to_datetime(out["obs_date"], errors="coerce")
    out["raw_value"] = pd.to_numeric(out["raw_value"], errors="coerce")
    out = out.assign(_dt=dt).dropna(subset=["_dt", "raw_value"])

    out["indicator_key"] = indicator_key
    out["obs_date"] = out["_dt"].dt.strftime("%Y-%m-%d")
    out["obs_year"] = out["_dt"].dt.year.astype(int)
    out["obs_month"] = out["_dt"].dt.month.astype(int)
    out["obs_quarter"] = out["_dt"].dt.quarter.astype(int)
    out["raw_value"] = out["raw_value"].astype(float)

    out = (
        out[FACT_COLUMNS]
        .drop_duplicates(subset=["indicator_key", "obs_date"], keep="last")
        .sort_values("obs_date")
        .reset_index(drop=True)
    )
    return out


def extract_fred_series(
        meta: IndicatorMeta,
        start_date: str = DEFAULT_START_DATE,
        end_date: str = DEFAULT_END_DATE,
) -> pd.DataFrame:
    """Fetches a series from FRED's CSV endpoint via direct urllib/pandas stream."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={meta.native_series_id}"
    last_err: Exception | None = None

    for attempt in range(1, HTTP_MAX_RETRIES + 1):
        try:
            raw_df = pd.read_csv(url, na_values=["", "NA", "."])
            if raw_df.shape[1] < 2:
                raise ValueError(f"Unexpected FRED CSV layout for {meta.native_series_id}")

            raw_df = raw_df.iloc[:, :2].copy()
            raw_df.columns = ["obs_date", "raw_value"]
            raw_df["_dt"] = pd.to_datetime(raw_df["obs_date"], errors="coerce")
            raw_df = raw_df.loc[
                (raw_df["_dt"] >= pd.to_datetime(start_date))
                & (raw_df["_dt"] <= pd.to_datetime(end_date))
                ]
            return _finalize_fact_frame(raw_df[["obs_date", "raw_value"]], meta.indicator_key)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < HTTP_MAX_RETRIES:
                time.sleep(HTTP_BACKOFF_SECONDS * attempt)

    raise RuntimeError(f"FRED extraction failed for {meta.indicator_key}: {last_err}")


def extract_bcb_series(
        meta: IndicatorMeta,
        start_date: str = DEFAULT_START_DATE,
        end_date: str = DEFAULT_END_DATE,
        session: requests.Session | None = None,
) -> pd.DataFrame:
    """Fetches a BCB SGS series in <=8-year chunks to respect BCB's 10-year daily window limit."""
    http = session or _build_retrying_session()
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)

    records: list[dict] = []
    chunk_start = start_dt

    while chunk_start <= end_dt:
        chunk_end = min(
            chunk_start + pd.DateOffset(years=BCB_CHUNK_YEARS) - pd.Timedelta(days=1),
            end_dt,
            )
        url = (
            f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{meta.native_series_id}/dados"
            f"?formato=json"
            f"&dataInicial={chunk_start.strftime('%d/%m/%Y')}"
            f"&dataFinal={chunk_end.strftime('%d/%m/%Y')}"
        )
        resp = http.get(url, timeout=25)
        if resp.status_code == 404:
            # Occurs if an early chunk precedes a series' inception date (e.g., PNAD 2012)
            chunk_start = chunk_end + pd.Timedelta(days=1)
            continue

        resp.raise_for_status()
        payload = resp.json()
        if isinstance(payload, list):
            records.extend(payload)

        chunk_start = chunk_end + pd.Timedelta(days=1)
        time.sleep(0.25)

    if not records:
        return pd.DataFrame(columns=FACT_COLUMNS)

    raw_df = pd.DataFrame(records)
    raw_df["obs_date"] = pd.to_datetime(raw_df["data"], format="%d/%m/%Y", errors="coerce")
    raw_df["raw_value"] = pd.to_numeric(raw_df["valor"], errors="coerce")
    return _finalize_fact_frame(raw_df[["obs_date", "raw_value"]], meta.indicator_key)


def extract_wb_series(
        meta: IndicatorMeta,
        start_date: str = DEFAULT_START_DATE,
        end_date: str = DEFAULT_END_DATE,
        session: requests.Session | None = None,
) -> pd.DataFrame:
    """Fetches an annual indicator from the World Bank WDI v2 JSON API."""
    http = session or _build_retrying_session()
    start_year = pd.to_datetime(start_date).year
    end_year = pd.to_datetime(end_date).year

    url = (
        f"https://api.worldbank.org/v2/country/{meta.country_iso3}/indicator/{meta.native_series_id}"
        f"?format=json&date={start_year}:{end_year}&per_page=1000"
    )
    resp = http.get(url, timeout=25)
    resp.raise_for_status()
    payload = resp.json()

    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        return pd.DataFrame(columns=FACT_COLUMNS)

    rows: list[dict] = []
    for item in payload[1]:
        val = item.get("value")
        yr_str = item.get("date")
        if val is not None and yr_str is not None:
            rows.append(
                {
                    "obs_date": f"{int(yr_str)}-12-31",
                    "raw_value": float(val),
                }
            )

    if not rows:
        return pd.DataFrame(columns=FACT_COLUMNS)

    return _finalize_fact_frame(pd.DataFrame(rows), meta.indicator_key)


def extract_single_indicator(
        meta: IndicatorMeta,
        start_date: str = DEFAULT_START_DATE,
        end_date: str = DEFAULT_END_DATE,
        session: requests.Session | None = None,
) -> pd.DataFrame:
    """Dispatches a single IndicatorMeta specification to its corresponding API extractor."""
    if meta.source_id == "FRED":
        return extract_fred_series(meta, start_date=start_date, end_date=end_date)
    if meta.source_id == "BCB_SGS":
        return extract_bcb_series(meta, start_date=start_date, end_date=end_date, session=session)
    if meta.source_id == "WB_WDI":
        return extract_wb_series(meta, start_date=start_date, end_date=end_date, session=session)
    raise ValueError(f"Unsupported source_id: {meta.source_id}")


def extract_all_indicators(
        indicators: tuple[IndicatorMeta, ...] = INDICATORS,
        start_date: str = DEFAULT_START_DATE,
        end_date: str = DEFAULT_END_DATE,
) -> dict[str, SourceExtractionResult]:
    """Extracts all registered indicators grouped by source_id for warehouse loading and ETL auditing."""
    session = _build_retrying_session()
    grouped: dict[str, list[IndicatorMeta]] = {}
    for meta in indicators:
        grouped.setdefault(meta.source_id, []).append(meta)

    results: dict[str, SourceExtractionResult] = {}
    for source_id, source_metas in grouped.items():
        frames: list[pd.DataFrame] = []
        errors: list[str] = []

        for meta in source_metas:
            print(f"  [{source_id:<7}] Extracting {meta.indicator_key:<24} ({meta.native_series_id})...")
            try:
                df = extract_single_indicator(
                    meta,
                    start_date=start_date,
                    end_date=end_date,
                    session=session,
                )
                frames.append(df)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{meta.indicator_key}: {exc}")
            time.sleep(0.15)

        combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=FACT_COLUMNS)
        succeeded = len(source_metas) - len(errors)

        if succeeded == len(source_metas):
            status = "SUCCESS"
            notes = f"Extracted all {succeeded} series cleanly."
        elif succeeded > 0:
            status = "PARTIAL"
            notes = "; ".join(errors)
        else:
            status = "FAILED"
            notes = "; ".join(errors)

        results[source_id] = SourceExtractionResult(
            source_id=source_id,
            series_attempted=len(source_metas),
            series_succeeded=succeeded,
            observations=combined,
            status=status,
            notes=notes,
        )

    return results


if __name__ == "__main__":
    # Smoke-test one live indicator from each of the 3 APIs (FRED, BCB_SGS, WB_WDI)
    sample_keys = {"US_FED_FUNDS", "BR_SELIC_TARGET", "BR_GINI_WDI"}
    sample_metas = tuple(m for m in INDICATORS if m.indicator_key in sample_keys)

    print("=== STEP 3 SMOKE TEST: LIVE API EXTRACTORS ===")
    sample_results = extract_all_indicators(indicators=sample_metas)

    summary_rows = []
    for src_id, res in sample_results.items():
        df = res.observations
        summary_rows.append(
            {
                "source_id": src_id,
                "status": res.status,
                "rows": len(df),
                "min_date": df["obs_date"].min() if not df.empty else None,
                "max_date": df["obs_date"].max() if not df.empty else None,
                "latest_val": round(float(df.iloc[-1]["raw_value"]), 4) if not df.empty else None,
            }
        )

    print("\n--- EXTRACTOR VERIFICATION SUMMARY ---")
    print(pd.DataFrame(summary_rows).to_string(index=False))