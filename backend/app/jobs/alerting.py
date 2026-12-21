"""Alert decision logic + optional webhook delivery."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta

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


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def in_cooldown(last: AlertDTO | None, now: datetime, cooldown_h: float) -> bool:
    """True if the same hub+hazard already alerted less than `cooldown_h` hours ago."""
    return last is not None and cooldown_h > 0 and now - last.created_at < timedelta(hours=cooldown_h)


async def deliver(http: httpx.AsyncClient, repo: AlertRepo, alert: AlertDTO, url: str,
                  hub_slug: str, secret: str = "") -> bool:
    """POST the alert to the webhook (signed with X-Signature when a secret is given); retry
    once; record delivery status. Receivers verify: HMAC-SHA256(secret, raw body)."""
    if not url:
        return False
    body = {"alert_id": alert.id, "hub": hub_slug, "hazard": alert.hazard,
            "old_score": alert.old_score, "new_score": alert.new_score, "delta": alert.delta,
            "created_at": alert.created_at.isoformat()}
    raw = json.dumps(body, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json"}
    if secret:
        headers["X-Signature"] = sign(secret, raw)
    info = ""
    for attempt in (1, 2):
        try:
            r = await http.post(url, content=raw, headers=headers, timeout=10)
            if r.status_code < 300:
                repo.mark_delivered(alert.id, f"HTTP {r.status_code} (attempt {attempt})")
                return True
            info = f"HTTP {r.status_code} (attempt {attempt})"
        except httpx.HTTPError as e:
            info = f"{type(e).__name__} (attempt {attempt})"
    log.warning("alert_delivery_failed", alert_id=alert.id, info=info)
    repo.mark_delivered(alert.id, info, delivered=False)
    return False
