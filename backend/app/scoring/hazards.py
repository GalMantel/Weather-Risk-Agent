"""Pure per-hazard scoring over plain dicts."""
from __future__ import annotations

from app.scoring.config import (ALERT_KEYWORDS, ALERT_SEVERITY_SCORE, EXPOSURE_COMPONENTS,
                                FORECAST_ANCHORS, HAZARDS)
from app.scoring.normalise import linear


def exposure_hazard(hazard: str, metrics: dict | None, nri: dict | None, coastal: bool) -> dict:
    """Weighted sum of components. Missing inputs are dropped, weights renormalised,
    and the key is listed in `missing`.

    Returns {"score", "components": {key: {...}}, "missing": [...]}. Every component has
    status "used" (value, score, weight, full_scale) or "missing" (weight, full_scale only);
    a key is never both, and `missing` is exactly the keys with status "missing".
    """
    comps: dict[str, dict] = {}
    missing: list[str] = []
    for key, (source, weight, full_scale) in EXPOSURE_COMPONENTS[hazard].items():
        if source == "metric":
            value = (metrics or {}).get(key)
        elif source == "nri":
            value = (nri or {}).get(key)
        else:
            value = 1.0 if coastal else 0.0
        if value is None:
            missing.append(key)
            comps[key] = {"status": "missing", "weight": weight, "full_scale": full_scale}
            continue
        s = linear(value, full_scale) if full_scale else 100.0 * float(value)  # flag: 0/1
        comps[key] = {"status": "used", "value": value, "score": round(s, 2), "weight": weight,
                      "full_scale": full_scale}
    used = [c for c in comps.values() if c["status"] == "used"]
    total_w = sum(c["weight"] for c in used)
    score = sum(c["score"] * c["weight"] for c in used) / total_w if total_w else 0.0
    return {"score": round(score, 2), "components": comps, "missing": missing}


def alert_hazard(event: str) -> str | None:
    e = event.lower()
    for kw, hazard in ALERT_KEYWORDS:
        if kw in e:
            return hazard
    return None


def current_hazard(hazard: str, forecast: dict | None, alerts: list[dict] | None) -> dict:
    """max(forecast_component, alert_component) for one hazard.

    alerts=None means the alert source failed (missing); [] means none active.
    """
    comps: dict[str, dict] = {}
    missing: list[str] = []
    f_score = 0.0
    anchor = FORECAST_ANCHORS.get(hazard)
    if anchor:
        key, full_scale = anchor
        value = (forecast or {}).get(key)
        if value is None:
            missing.append(key)
        else:
            f_score = linear(value, full_scale)
            comps["forecast"] = {"key": key, "value": value, "score": round(f_score, 2),
                                 "full_scale": full_scale}
    a_score = 0.0
    if alerts is None:
        missing.append("nws_alerts")
    else:
        matched = [(ALERT_SEVERITY_SCORE.get(a.get("severity", ""), 0), a.get("event", ""))
                   for a in alerts if alert_hazard(a.get("event", "")) == hazard]
        if matched:
            a_score, event = max(matched)
            comps["alert"] = {"event": event, "score": float(a_score)}
    return {"score": round(max(f_score, a_score), 2), "components": comps, "missing": missing}


def current_all(forecast: dict | None, alerts: list[dict] | None) -> dict[str, dict]:
    return {h: current_hazard(h, forecast, alerts) for h in HAZARDS}
