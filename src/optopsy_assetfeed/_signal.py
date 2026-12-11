"""The attention-spike signal and its data providers."""

import json
import os
import urllib.parse
import urllib.request
from typing import Callable

import pandas as pd

# A provider returns daily mention counts for one asset as a DataFrame with
# columns ``date`` and ``value`` (value may be missing on quiet days).
MentionsProvider = Callable[[str, str, int], pd.DataFrame]

_API = "https://api.assetfeed.com/api/v2/get_chart_data"
_ALLOWED_DAYS = (7, 30, 90, 365)


def _pick_days(days: int) -> int:
    for allowed in _ALLOWED_DAYS:
        if days <= allowed:
            return allowed
    return _ALLOWED_DAYS[-1]


def rest_provider(api_key: str | None = None) -> MentionsProvider:
    """Read daily mentions from the AssetFeed REST API.

    The key comes from ``api_key`` or the ``ASSETFEED_API_KEY`` variable.
    The API accepts ``days`` of 7, 30, 90 or 365.
    """

    def fetch(asset_class: str, identifier: str, days: int) -> pd.DataFrame:
        key = api_key or os.environ.get("ASSETFEED_API_KEY")
        if not key:
            raise RuntimeError("Set ASSETFEED_API_KEY or pass api_key.")
        query = urllib.parse.urlencode(
            {
                "class": asset_class,
                "identifier": identifier,
                "kind": "mentions",
                "days": _pick_days(days),
            }
        )
        request = urllib.request.Request(
            f"{_API}?{query}", headers={"X-Api-Token": key}
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
        series = (payload.get("data") or {}).get("series") or []
        return pd.DataFrame(series, columns=["date", "value"])

    return fetch


def csv_provider(path: str) -> MentionsProvider:
    """Replay saved mentions from a CSV with columns symbol, date, value.

    Useful for tests and for runs that must not call the network.
    """
    table = pd.read_csv(path)

    def fetch(asset_class: str, identifier: str, days: int) -> pd.DataFrame:
        rows = table[table["symbol"] == identifier]
        return rows[["date", "value"]].reset_index(drop=True)

    return fetch


def _spike_dates(
    series: pd.DataFrame, threshold: float, lookback: int, min_mentions: int
) -> set[pd.Timestamp]:
    if series.empty:
        return set()
    frame = series.copy()
    frame["date"] = pd.to_datetime(frame["date"]).dt.normalize()
    frame = frame.sort_values("date").drop_duplicates("date").set_index("date")
    values = pd.to_numeric(frame["value"], errors="coerce")
    # Average of the previous days only, so a spike never lifts its own baseline.
    baseline = values.shift(1).rolling(lookback, min_periods=lookback).mean()
    flagged = (values >= min_mentions) & (baseline > 0) & (values >= threshold * baseline)
    return set(flagged[flagged].index)


def assetfeed_attention_spike(
    threshold: float = 2.0,
    lookback: int = 20,
    min_mentions: int = 20,
    days: int = 365,
    asset_class: str = "stock",
    provider: MentionsProvider | None = None,
) -> Callable[[pd.DataFrame], "pd.Series[bool]"]:
    """Signal that is True on days a stock is discussed far more than usual.

    A day counts when its mention count is at least ``threshold`` times the
    average of the previous ``lookback`` days and at least ``min_mentions``.
    AssetFeed numbers are daily, one value per UTC day, so this is a daily
    filter for entries or exits. History goes back up to 365 days.

    Args:
        threshold: Spike size against the recent average (2.0 means twice).
        lookback: Number of earlier days that form the average.
        min_mentions: Ignore days with fewer mentions, quiet tickers are noisy.
        days: How much history to request (7, 30, 90 or 365).
        asset_class: AssetFeed class, ``stock`` by default.
        provider: Where mentions come from. Defaults to the REST API.
    """
    if threshold <= 0 or lookback < 1:
        raise ValueError("threshold must be positive and lookback at least 1")
    source = provider or rest_provider()
    cache: dict[str, set[pd.Timestamp]] = {}

    def _signal(data: pd.DataFrame) -> "pd.Series[bool]":
        dates = pd.to_datetime(data["quote_date"]).dt.normalize()
        result = pd.Series(False, index=data.index, dtype=bool)
        for symbol in data["underlying_symbol"].dropna().unique():
            if symbol not in cache:
                series = source(asset_class, str(symbol), days)
                cache[symbol] = _spike_dates(series, threshold, lookback, min_mentions)
            rows = data["underlying_symbol"] == symbol
            result[rows] = dates[rows].isin(cache[symbol])
        return result

    return _signal
