"""Gathers inputs (cache-backed) and computes/stores scores. Impure glue over pure engine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.data import fema_nri, nws, open_meteo
from app.db.repositories import CacheRepo, HubDTO, ScoreRepo
from app.scoring import engine

DATA_VERSION = "v2"  # v2: FEMA *_AFREQ frequency components + gust_days (v1 used *_RISKS)


@dataclass
class ScoreContext:
    session: Session
    settings: Settings
    http: httpx.AsyncClient
    today: Callable[[], date] = date.today
    nri_snapshot: dict | None = None  # injectable for tests


async def exposure_inputs(hub: HubDTO, ctx: ScoreContext) -> tuple[dict | None, dict | None, dict, list[str]]:
    cov: dict = {"missing": [], "stale": []}
    sources = ["Open-Meteo archive", "FEMA NRI"]
    metrics = None
    start, end = open_meteo.baseline_range(ctx.today())
    try:
        daily, meta = await open_meteo.fetch_archive(ctx.http, CacheRepo(ctx.session), hub.lat,
                                                     hub.lon, start, end)
        metrics = engine.climate_metrics(daily) or None
        if meta["stale"]:
            cov["stale"].append("open-meteo-archive")
    except Exception:
        cov["missing"].append("open-meteo-archive")
    if metrics is None and "open-meteo-archive" not in cov["missing"]:
        cov["missing"].append("open-meteo-archive")
    nri = fema_nri.nri_for_county(hub.county_fips, ctx.nri_snapshot)
    if nri is None:
        cov["missing"].append("fema-nri")
    return metrics, nri, cov, sources


async def current_inputs(hub: HubDTO, ctx: ScoreContext) -> tuple[dict | None, list | None, dict, list[str]]:
    cov: dict = {"missing": [], "stale": []}
    forecast = alerts = None
    try:
        daily, meta = await open_meteo.fetch_forecast(ctx.http, CacheRepo(ctx.session), hub.lat, hub.lon)
        forecast = engine.forecast_summary(daily)
        if meta["stale"]:
            cov["stale"].append("open-meteo-forecast")
    except Exception:
        cov["missing"].append("open-meteo-forecast")
    try:
        alerts, meta = await nws.fetch_alerts(ctx.http, CacheRepo(ctx.session), hub.lat, hub.lon,
                                              ctx.settings.nws_user_agent)
        if meta["stale"]:
            cov["stale"].append("nws-alerts")
    except Exception:
        cov["missing"].append("nws-alerts")
    return forecast, alerts, cov, ["Open-Meteo forecast", "NWS alerts"]


async def compute_hub(hub: HubDTO, kind: str, ctx: ScoreContext, store: bool = True) -> dict:
    """Compute all hazards + composite for a hub; optionally persist. Returns
    {"scores": {hazard: {...}}, "sources": [...]}"""
    if kind == "exposure":
        metrics, nri, cov, sources = await exposure_inputs(hub, ctx)
        scores = engine.compute_exposure(metrics, nri, hub.coastal, cov)
    else:
        forecast, alerts, cov, sources = await current_inputs(hub, ctx)
        scores = engine.compute_current(forecast, alerts, cov)
    # Degraded results (missing inputs) are never persisted: they would be reused as if valid.
    if store and not any(r["data_coverage"].get("missing") for r in scores.values()):
        repo = ScoreRepo(ctx.session)
        for hazard, r in scores.items():
            repo.add(hub.id, kind, hazard, r["score"], r["band"], r["components"],
                     r["data_coverage"], DATA_VERSION)
    return {"scores": scores, "sources": sources}


async def get_scores(hub: HubDTO, kind: str, ctx: ScoreContext) -> dict:
    """Exposure: latest stored (compute on first use). Current: always recomputed (cached inputs)."""
    if kind == "exposure":
        repo = ScoreRepo(ctx.session)
        stored = {h: repo.latest(hub.id, "exposure", h) for h in (*engine.HAZARDS, "composite")}
        if (all(stored.values()) and all(s.data_version == DATA_VERSION for s in stored.values())
                and not any(s.data_coverage.get("missing") for s in stored.values())):
            return {"scores": {h: {"score": s.score, "band": s.band, "components": s.components,
                                   "data_coverage": s.data_coverage} for h, s in stored.items()},
                    "sources": ["Open-Meteo archive", "FEMA NRI"]}
    return await compute_hub(hub, kind, ctx)
