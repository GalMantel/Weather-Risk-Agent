"""Alert decision logic + optional webhook delivery."""
from __future__ import annotations

import httpx

from app.db.repositories import AlertDTO, AlertRepo
from app.observability.logging import get_logger

log = get_logger("alerting")


def should_alert(old_score: float | None, old_band: str | None, new_score: float,
                 new_band: str, threshold: float) -> bool:
    """First-ever score is a baseline (no alert). Otherwise alert on |delta| >= threshold or band change."""
    if old_score is None:
        return False
    return abs(new_score - old_score) >= threshold or (old_band is not None and old_band != new_band)


async def deliver(http: httpx.AsyncClient, repo: AlertRepo, alert: AlertDTO, url: str,
                  hub_slug: str) -> bool:
    """POST the alert to the webhook; retry once; record delivery status."""
    if not url:
        return False
    body = {"alert_id": alert.id, "hub": hub_slug, "hazard": alert.hazard,
            "old_score": alert.old_score, "new_score": alert.new_score, "delta": alert.delta,
            "created_at": alert.created_at.isoformat()}
    info = ""
    for attempt in (1, 2):
        try:
            r = await http.post(url, json=body, timeout=10)
            if r.status_code < 300:
                repo.mark_delivered(alert.id, f"HTTP {r.status_code} (attempt {attempt})")
                return True
            info = f"HTTP {r.status_code} (attempt {attempt})"
        except httpx.HTTPError as e:
            info = f"{type(e).__name__} (attempt {attempt})"
    log.warning("alert_delivery_failed", alert_id=alert.id, info=info)
    repo.mark_delivered(alert.id, info, delivered=False)
    return False
