"""Read-through cache over CacheRepo with stale-on-failure fallback."""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from app.db.repositories import CacheRepo, make_cache_key

# TTLs in seconds, per plan. FEMA NRI comes from the bundled snapshot (no network).
TTL = {
    "open-meteo-archive": 30 * 24 * 3600,
    "open-meteo-forecast": 3600,
    "nws-alerts": 600,
}


async def cached_fetch(
    repo: CacheRepo,
    source: str,
    params: dict,
    fetch: Callable[[], Awaitable[Any]],
    ttl_seconds: int | None = None,
) -> tuple[Any, dict]:
    """Return (payload, meta). meta = {"cached": bool, "stale": bool}.

    Fresh hit -> cached. Miss -> fetch and store. Fetch failure -> serve stale
    entry flagged stale=True, or re-raise if none exists.
    """
    key = make_cache_key(source, params)
    hit = repo.get(key)
    if hit is not None:
        return hit.payload, {"cached": True, "stale": False}
    try:
        payload = await fetch()
    except Exception:
        stale = repo.get(key, allow_stale=True)
        if stale is None:
            raise
        return stale.payload, {"cached": True, "stale": True}
    repo.put(key, source, payload, ttl_seconds if ttl_seconds is not None else TTL[source])
    return payload, {"cached": False, "stale": False}
