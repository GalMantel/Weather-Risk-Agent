"""Typed tool registry. Each tool returns data + sources + data_coverage (+ evidence)."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Awaitable, Callable

from pydantic import BaseModel, ValidationError

from app.agent import schemas as S
from app.data import open_meteo
from app.db.models import utcnow
from app.db.repositories import CacheRepo, HubDTO, HubRepo, ScoreRepo
from app.scoring import engine
from app.scoring.config import COMPOSITE_WEIGHTS
from app.scoring.service import ScoreContext, get_scores


class ToolError(Exception):
    pass


def resolve_hub(ctx: ScoreContext, name: str) -> HubDTO:
    n = name.strip().lower().replace(" ", "-")
    for h in HubRepo(ctx.session).list():
        if n in (h.slug, h.city.lower().replace(" ", "-"), h.name.lower().replace(" ", "-")):
            return h
    raise ToolError(f"'{name}' is not one of the 12 supported hubs")


def _score_results(hub: HubDTO, kind: str, scores: dict, hazards: list[str]) -> list[S.ScoreResult]:
    out = []
    for hz in hazards:
        r = scores[hz]
        out.append(S.ScoreResult(hub=hub.slug, hazard=hz, kind=kind, score=r["score"], band=r["band"],
                                 components=r["components"],
                                 confidence=engine.confidence(r["data_coverage"])))
    return out


def _evidence(srcs: list[str], res: list[S.ScoreResult], kind: str) -> list[S.Evidence]:
    period = "10-year baseline" if kind == "exposure" else "next 7 days"
    return [S.Evidence(source=", ".join(srcs), metric=f"{r.kind} {r.hazard} score ({r.hub})",
                       value=f"{r.score:.1f} ({r.band})", period=period) for r in res]


def _merge_cov(covs: list[dict], hubs: list[str] | None = None) -> dict:
    """Union coverage across results. With `hubs` (parallel to `covs`) entries are prefixed
    "hub:item" so one hub's missing component is never confused with another hub's used one."""
    def tag(i: int, x: str) -> str:
        return f"{hubs[i]}:{x}" if hubs else x
    return {k: sorted({tag(i, x) for i, c in enumerate(covs) for x in c.get(k, [])})
            for k in ("missing", "stale", "proxies")}


async def list_hubs(ctx: ScoreContext, a: S.ListHubsArgs) -> S.ToolResult:
    hubs = HubRepo(ctx.session).list()
    if a.region:
        hubs = [h for h in hubs if h.region.lower() == a.region.lower()]
    return S.ToolResult(tool="list_hubs", data=[
        {"slug": h.slug, "name": h.name, "state": h.state, "region": h.region} for h in hubs],
        sources=["hub registry"])


async def get_risk_score(ctx: ScoreContext, a: S.GetRiskScoreArgs) -> S.ToolResult:
    hub = resolve_hub(ctx, a.hub)
    r = await get_scores(hub, a.kind, ctx)
    res = _score_results(hub, a.kind, r["scores"], [a.hazard])
    return S.ToolResult(tool="get_risk_score", data=res[0].model_dump(), sources=r["sources"],
                        data_coverage=r["scores"][a.hazard]["data_coverage"],
                        evidence=_evidence(r["sources"], res, a.kind), scores=res)


async def rank_hubs(ctx: ScoreContext, a: S.RankHubsArgs) -> S.ToolResult:
    hubs = HubRepo(ctx.session).list(a.region) if a.region else HubRepo(ctx.session).list()
    if not hubs:
        raise ToolError(f"no hubs in region '{a.region}'")
    res: list[S.ScoreResult] = []
    covs, cov_hubs, sources = [], [], []
    for h, r in zip(hubs, await asyncio.gather(*(get_scores(h, a.kind, ctx) for h in hubs))):
        res += _score_results(h, a.kind, r["scores"], [a.hazard])
        covs.append(r["scores"][a.hazard]["data_coverage"])
        cov_hubs.append(h.slug)
        sources = r["sources"]
    res.sort(key=lambda x: x.score, reverse=True)
    top = res[:a.top_n]
    return S.ToolResult(tool="rank_hubs", data=[x.model_dump() for x in top], sources=sources,
                        data_coverage=_merge_cov(covs, cov_hubs), evidence=_evidence(sources, top, a.kind),
                        scores=top)


async def compare_hubs(ctx: ScoreContext, a: S.CompareHubsArgs) -> S.ToolResult:
    hazards = list(a.hazards) or ["composite"]
    res: list[S.ScoreResult] = []
    covs, cov_hubs, sources = [], [], []
    hub_list = [resolve_hub(ctx, name) for name in a.hubs]
    for hub, r in zip(hub_list, await asyncio.gather(*(get_scores(h, "exposure", ctx) for h in hub_list))):
        res +=_score_results(hub, "exposure", r["scores"], hazards)
        covs += [r["scores"][hz]["data_coverage"] for hz in hazards]
        cov_hubs += [hub.slug] * len(hazards)
        sources = r["sources"]
    table: dict = {}
    for x in res:
        table.setdefault(x.hub, {})[x.hazard] = {"score": x.score, "band": x.band}
    return S.ToolResult(tool="compare_hubs", data=table, sources=sources,
                        data_coverage=_merge_cov(covs, cov_hubs), evidence=_evidence(sources, res, "exposure"),
                        scores=res)


def stat_value(metric: str, daily: dict) -> tuple[float, str]:
    n = len(daily.get("time") or [])
    if not n:
        raise ToolError("no data for that period")
    m = engine.climate_metrics(daily)
    snow = [v for v in daily.get("snowfall_sum") or [] if v is not None]
    tmax = [v for v in daily.get("temperature_2m_max") or [] if v is not None]
    prec = [v for v in daily.get("precipitation_sum") or [] if v is not None]
    years = n / 365.25
    # climate_metrics gives per-year averages; for a single year that is the count itself
    table = {
        "snow_day_pct": (100.0 * sum(1 for v in snow if v >= 1.0) / len(snow) if snow else None, "% of days"),
        "snow_days": (m.get("snow_days", 0) * years if snow else None, "days"),
        "heavy_snow_days": (m.get("heavy_snow_days", 0) * years if snow else None, "days"),
        "hot_days": (m.get("hot_days", 0) * years if tmax else None, "days"),
        "heavy_rain_days": (m.get("heavy_rain_days", 0) * years if prec else None, "days"),
        "cold_days": (m.get("cold_days", 0) * years if daily.get("temperature_2m_min") else None, "days"),
        "max_1day_precip_mm": (m.get("max_1day_precip"), "mm"),
        "avg_tmax_c": (sum(tmax) / len(tmax) if tmax else None, "deg C"),
        "total_precip_mm": (sum(prec) if prec else None, "mm"),
    }
    v, unit = table[metric]
    if v is None:
        raise ToolError(f"metric {metric} unavailable")
    return round(v, 2), unit


def _definitions() -> dict[str, str]:
    from app.scoring import config as C
    return {
        "snow_day_pct": f"share of days with snowfall >= {C.SNOW_DAY_CM:g} cm",
        "snow_days": f"days with snowfall >= {C.SNOW_DAY_CM:g} cm",
        "heavy_snow_days": f"days with snowfall >= {C.HEAVY_SNOW_CM:g} cm",
        "hot_days": f"days with max temperature > {C.HEAT_THRESHOLD_C:g} C",
        "heavy_rain_days": f"days with precipitation >= {C.HEAVY_RAIN_MM:g} mm",
        "cold_days": f"days with min temperature < {C.COLD_THRESHOLD_C:g} C",
        "max_1day_precip_mm": "largest single-day precipitation",
        "avg_tmax_c": "mean daily maximum temperature",
        "total_precip_mm": "total precipitation",
    }


async def get_climate_stats(ctx: ScoreContext, a: S.GetClimateStatsArgs) -> S.ToolResult:
    hub = resolve_hub(ctx, a.hub)
    year = a.year or ctx.today().year - 1
    if year >= ctx.today().year:
        raise ToolError("only completed calendar years are supported")
    daily, meta = await open_meteo.fetch_archive(ctx.http, CacheRepo(ctx.session), hub.lat, hub.lon,
                                                 f"{year}-01-01", f"{year}-12-31")
    value, unit = stat_value(a.metric, daily)
    cov = {"missing": [], "stale": ["open-meteo-archive"] if meta["stale"] else [], "proxies": []}
    definition = _definitions()[a.metric]
    data = {"hub": hub.slug, "metric": a.metric, "year": year, "value": value, "unit": unit,
            "definition": definition, "days_in_sample": len(daily.get("time") or [])}
    return S.ToolResult(tool="get_climate_stats", data=data, sources=["Open-Meteo archive"],
                        data_coverage=cov,
                        evidence=[S.Evidence(source="Open-Meteo archive", metric=f"{a.metric} ({hub.slug}): {definition}",
                                             value=f"{value} {unit}", period=f"calendar year {year}")])


async def explain_score(ctx: ScoreContext, a: S.ExplainScoreArgs) -> S.ToolResult:
    hub = resolve_hub(ctx, a.hub)
    r = await get_scores(hub, "exposure", ctx)
    res = _score_results(hub, "exposure", r["scores"], [a.hazard])
    data = {"hub": hub.slug, "hazard": a.hazard, "score": res[0].score, "band": res[0].band,
            "components": res[0].components,
            "composite_weights": COMPOSITE_WEIGHTS if a.hazard == "composite" else None}
    return S.ToolResult(tool="explain_score", data=data, sources=r["sources"],
                        data_coverage=r["scores"][a.hazard]["data_coverage"],
                        evidence=_evidence(r["sources"], res, "exposure"), scores=res)


async def get_score_history(ctx: ScoreContext, a: S.GetScoreHistoryArgs) -> S.ToolResult:
    hub = resolve_hub(ctx, a.hub)
    since = utcnow() - timedelta(days=a.days)
    repo = ScoreRepo(ctx.session)
    data = {k: [{"computed_at": p.computed_at.isoformat(), "score": p.score, "band": p.band}
                for p in repo.history(hub.id, k, a.hazard, since)] for k in ("exposure", "current")}
    cov = {"missing": [] if any(data.values()) else ["score-history"], "stale": [], "proxies": []}
    return S.ToolResult(tool="get_score_history", data={"hub": hub.slug, "hazard": a.hazard,
                                                        "days": a.days, "series": data},
                        sources=["stored risk scores"], data_coverage=cov)


async def get_current_risk(ctx: ScoreContext, a: S.GetCurrentRiskArgs) -> S.ToolResult:
    hub = resolve_hub(ctx, a.hub)
    r = await get_scores(hub, "current", ctx)
    hz = ["winter", "hurricane", "flood", "heat", "severe_storm", "composite"]
    res = _score_results(hub, "current", r["scores"], hz)
    top = r["scores"]["composite"]["components"].get("top_hazard")
    data = {"hub": hub.slug, "overall": res[-1].model_dump(), "top_hazard": top,
            "by_hazard": [x.model_dump() for x in res[:-1]],
            "note": "Hurricane current risk comes from NWS alerts only."}
    return S.ToolResult(tool="get_current_risk", data=data, sources=r["sources"],
                        data_coverage=r["scores"]["composite"]["data_coverage"],
                        evidence=_evidence(r["sources"], res[-1:], "current"), scores=res)


Handler = Callable[[ScoreContext, BaseModel], Awaitable[S.ToolResult]]
TOOLS: dict[str, tuple[type[BaseModel], Handler, str]] = {
    "list_hubs": (S.ListHubsArgs, list_hubs, "List the 12 hubs, optionally by region."),
    "get_risk_score": (S.GetRiskScoreArgs, get_risk_score, "Score for one hub/hazard (exposure|current)."),
    "rank_hubs": (S.RankHubsArgs, rank_hubs, "Rank hubs by hazard score, highest first."),
    "compare_hubs": (S.CompareHubsArgs, compare_hubs, "Compare exposure scores of hubs."),
    "get_climate_stats": (S.GetClimateStatsArgs, get_climate_stats,
                          "Historical stat for a hub and calendar year (default last year)."),
    "explain_score": (S.ExplainScoreArgs, explain_score, "Component breakdown of an exposure score."),
    "get_score_history": (S.GetScoreHistoryArgs, get_score_history, "Stored score history."),
    "get_current_risk": (S.GetCurrentRiskArgs, get_current_risk, "7-day forecast + live NWS alerts risk."),
}


def describe_tools() -> str:
    import json
    return "\n".join(f"- {n}: {d} args={json.dumps(m.model_json_schema().get('properties', {}))}"
                     for n, (m, _, d) in TOOLS.items())


async def execute_tool(ctx: ScoreContext, name: str, args: dict) -> S.ToolResult:
    """Validate args, run, and convert any failure into an ok=False ToolResult."""
    if name not in TOOLS:
        return S.ToolResult(tool=name, ok=False, error=f"unknown tool '{name}'")
    model, handler, _ = TOOLS[name]
    try:
        parsed = model.model_validate(args)
    except ValidationError as e:
        return S.ToolResult(tool=name, ok=False, error=f"invalid arguments: {e.errors(include_url=False)}")
    try:
        return await handler(ctx, parsed)
    except ToolError as e:
        return S.ToolResult(tool=name, ok=False, error=str(e))
    except Exception as e:  # data/network failure: surface cleanly, never crash the agent
        return S.ToolResult(tool=name, ok=False, error=f"{type(e).__name__}: {e}")
