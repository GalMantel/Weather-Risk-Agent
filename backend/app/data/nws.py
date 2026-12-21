"""NWS active alerts client (User-Agent required), cached 10 min."""
from __future__ import annotations

import httpx

from app.data.cache import cached_fetch
from app.data.http import get_json
from app.db.repositories import CacheRepo

ALERTS_URL = "https://api.weather.gov/alerts/active"


def parse_alerts(payload: dict) -> list[dict]:
    out = []
    for f in payload.get("features", []):
        p = f.get("properties", {})
        out.append({"event": p.get("event", ""), "severity": p.get("severity", ""),
                    "headline": p.get("headline", ""), "ends": p.get("ends")})
    return out


async def fetch_alerts(client: httpx.AsyncClient, cache: CacheRepo | None, lat: float, lon: float,
                       user_agent: str) -> tuple[list[dict], dict]:
    params = {"point": f"{lat:.4f},{lon:.4f}"}

    async def go() -> list[dict]:
        return parse_alerts(await get_json(client, ALERTS_URL, params,
                                           headers={"User-Agent": user_agent,
                                                    "Accept": "application/geo+json"}))

    if cache is None:
        return await go(), {"cached": False, "stale": False}
    return await cached_fetch(cache, "nws-alerts", params, go)
