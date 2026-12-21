"""Warm the exposure scores: downloads and caches the 10-year history for every hub."""
from __future__ import annotations

import asyncio

from app.db.repositories import HubRepo, ScoreRepo
from app.db.session import session_scope
from app.observability.logging import get_logger
from app.scoring import service
from app.scoring.service import ScoreContext

log = get_logger("prewarm")


async def prewarm(session_factory, settings, http, pause_s: float = 1.0) -> dict:
    """Compute (and store) exposure scores for hubs that have none. One hub at a time with a
    short pause, because the Open-Meteo free tier is rate limited. Failures never raise:
    a hub that fails is reported and will be retried on first use."""
    done: list[str] = []
    failed: list[str] = []
    with session_scope(session_factory) as s:
        ctx = ScoreContext(session=s, settings=settings, http=http)
        for hub in HubRepo(s).list():
            try:
                if ScoreRepo(s).latest(hub.id, "exposure", "composite") is None:
                    await service.get_scores(hub, "exposure", ctx)
                    await asyncio.sleep(pause_s)
                ok = ScoreRepo(s).latest(hub.id, "exposure", "composite") is not None
                (done if ok else failed).append(hub.slug)
            except Exception as e:  # noqa: BLE001
                failed.append(hub.slug)
                log.warning("prewarm_hub_failed", hub=hub.slug, error=f"{type(e).__name__}: {e}"[:200])
    log.info("prewarm_done", warm=len(done), failed=failed)
    return {"warm": done, "failed": failed}
