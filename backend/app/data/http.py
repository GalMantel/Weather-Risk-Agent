"""Shared HTTP helper."""
from __future__ import annotations

import asyncio

import httpx

MAX_429_RETRIES = 3
MAX_WAIT_S = 70.0  # Open-Meteo's limit window is one minute


async def get_json(client: httpx.AsyncClient, url: str, params: dict | None = None,
                   headers: dict | None = None, timeout: float = 30,
                   sleep=asyncio.sleep) -> dict:
    """GET JSON. On 429, wait for Retry-After (capped) and retry a few times."""
    for attempt in range(MAX_429_RETRIES + 1):
        r = await client.get(url, params=params, headers=headers, timeout=timeout)
        if r.status_code == 429 and attempt < MAX_429_RETRIES:
            try:
                wait = float(r.headers.get("Retry-After", 5))
            except ValueError:
                wait = 5.0
            await sleep(min(max(wait, 1.0), MAX_WAIT_S))
            continue
        r.raise_for_status()
        return r.json()
    raise AssertionError("unreachable")
