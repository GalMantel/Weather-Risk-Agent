"""Open-Meteo archive (10y history) and forecast (7 days) clients, cached."""
from __future__ import annotations

from datetime import date

import httpx

from app.data.cache import cached_fetch
from app.data.http import get_json
from app.db.repositories import CacheRepo

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_VARS = ("temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,"
                "wind_gusts_10m_max")
FORECAST_VARS = "temperature_2m_max,precipitation_sum,snowfall_sum,wind_gusts_10m_max"


def baseline_range(today: date | None = None, years: int = 10) -> tuple[str, str]:
    """Last `years` full calendar years."""
    y = (today or date.today()).year
    return f"{y - years}-01-01", f"{y - 1}-12-31"


async def fetch_archive(client: httpx.AsyncClient, cache: CacheRepo | None, lat: float, lon: float,
                        start: str, end: str) -> tuple[dict, dict]:
    """Return (daily payload, meta{cached, stale})."""
    params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
              "daily": ARCHIVE_VARS, "timezone": "UTC"}

    async def go() -> dict:
        return (await get_json(client, ARCHIVE_URL, params))["daily"]

    if cache is None:
        return await go(), {"cached": False, "stale": False}
    return await cached_fetch(cache, "open-meteo-archive", params, go)


async def fetch_forecast(client: httpx.AsyncClient, cache: CacheRepo | None, lat: float,
                         lon: float) -> tuple[dict, dict]:
    params = {"latitude": lat, "longitude": lon, "daily": FORECAST_VARS, "forecast_days": 7,
              "timezone": "UTC"}

    async def go() -> dict:
        return (await get_json(client, FORECAST_URL, params))["daily"]

    if cache is None:
        return await go(), {"cached": False, "stale": False}
    return await cached_fetch(cache, "open-meteo-forecast", params, go)
