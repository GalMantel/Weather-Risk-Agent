"""Scoring engine: climate metrics, composite, bands, confidence. Pure functions."""
from __future__ import annotations

from app.scoring.config import (COLD_THRESHOLD_C, COMPOSITE_WEIGHTS, HAZARDS, HEAT_THRESHOLD_C,
                                GUST_DAY_KMH, HEAVY_RAIN_MM, HEAVY_SNOW_CM, SNOW_DAY_CM)
from app.scoring.hazards import current_all, exposure_hazard
from app.scoring.normalise import band


def _clean(xs: list) -> list:
    return [x for x in xs if x is not None]


def longest_streak(flags: list[bool]) -> int:
    best = run = 0
    for f in flags:
        run = run + 1 if f else 0
        best = max(best, run)
    return best


def climate_metrics(daily: dict) -> dict:
    """Annualised metrics from an Open-Meteo daily payload (time, snowfall_sum,
    temperature_2m_min/max, precipitation_sum, wind_gusts_10m_max). Counts are per-year averages."""
    times = daily.get("time") or []
    n = len(times)
    if n == 0:
        return {}
    years = n / 365.25
    snow = daily.get("snowfall_sum") or [None] * n
    tmin = daily.get("temperature_2m_min") or [None] * n
    tmax = daily.get("temperature_2m_max") or [None] * n
    prec = daily.get("precipitation_sum") or [None] * n
    gust = daily.get("wind_gusts_10m_max") or [None] * n

    def per_year(vals, pred):
        return sum(1 for v in vals if v is not None and pred(v)) / years

    out: dict = {"years": round(years, 2)}
    if _clean(snow):
        out["snow_days"] = per_year(snow, lambda v: v >= SNOW_DAY_CM)
        out["heavy_snow_days"] = per_year(snow, lambda v: v >= HEAVY_SNOW_CM)
    if _clean(tmin):
        out["cold_days"] = per_year(tmin, lambda v: v < COLD_THRESHOLD_C)
    if _clean(tmax):
        out["hot_days"] = per_year(tmax, lambda v: v > HEAT_THRESHOLD_C)
        out["hot_streak"] = float(longest_streak([v is not None and v > HEAT_THRESHOLD_C for v in tmax]))
    if _clean(prec):
        out["heavy_rain_days"] = per_year(prec, lambda v: v >= HEAVY_RAIN_MM)
        out["max_1day_precip"] = max(_clean(prec))
    if _clean(gust):
        out["gust_days"] = per_year(gust, lambda v: v > GUST_DAY_KMH)
    return out


def forecast_summary(daily: dict) -> dict:
    snow, prec = _clean(daily.get("snowfall_sum") or []), _clean(daily.get("precipitation_sum") or [])
    tmax, gust = _clean(daily.get("temperature_2m_max") or []), _clean(daily.get("wind_gusts_10m_max") or [])
    out: dict = {}
    if snow:
        out["snow_7d_cm"] = sum(snow)
    if prec:
        out["max_1day_precip_mm"] = max(prec)
    if tmax:
        out["max_tmax_c"] = max(tmax)
    if gust:
        out["max_gust_kmh"] = max(gust)
    return out


def confidence(coverage: dict) -> str:
    """high = all fresh; medium = stale cache or proxy; low = >=1 component missing."""
    if coverage.get("missing"):
        return "low"
    if coverage.get("stale") or coverage.get("proxies"):
        return "medium"
    return "high"


def _coverage(missing: list[str], extra: dict | None) -> dict:
    extra = extra or {}
    return {"missing": sorted(set(missing) | set(extra.get("missing", []))),
            "stale": sorted(set(extra.get("stale", []))),
            "proxies": sorted(set(extra.get("proxies", [])))}


def compute_exposure(metrics: dict | None, nri: dict | None, coastal: bool,
                     input_coverage: dict | None = None) -> dict[str, dict]:
    """Return {hazard|'composite': {score, band, components, data_coverage}}."""
    out: dict[str, dict] = {}
    all_missing: list[str] = []
    for h in HAZARDS:
        r = exposure_hazard(h, metrics, nri, coastal)
        all_missing += [f"{h}.{k}" for k in r["missing"]]
        out[h] = {"score": r["score"], "band": band(r["score"]), "components": r["components"],
                  "data_coverage": _coverage([f"{h}.{k}" for k in r["missing"]], input_coverage)}
    comp = round(sum(out[h]["score"] * w for h, w in COMPOSITE_WEIGHTS.items()), 2)
    out["composite"] = {
        "score": comp, "band": band(comp),
        "components": {h: {"score": out[h]["score"], "weight": w} for h, w in COMPOSITE_WEIGHTS.items()},
        "data_coverage": _coverage(all_missing, input_coverage)}
    return out


def compute_current(forecast: dict | None, alerts: list[dict] | None,
                    input_coverage: dict | None = None) -> dict[str, dict]:
    """Per-hazard current risk; 'composite' = max hazard (worst credible in next 7 days)."""
    out: dict[str, dict] = {}
    all_missing: list[str] = []
    for h, r in current_all(forecast, alerts).items():
        all_missing += [f"{h}.{k}" for k in r["missing"]]
        out[h] = {"score": r["score"], "band": band(r["score"]), "components": r["components"],
                  "data_coverage": _coverage([f"{h}.{k}" for k in r["missing"]], input_coverage)}
    top = max(HAZARDS, key=lambda h: out[h]["score"])
    out["composite"] = {"score": out[top]["score"], "band": band(out[top]["score"]),
                        "components": {"top_hazard": top,
                                       **{h: out[h]["score"] for h in HAZARDS}},
                        "data_coverage": _coverage(all_missing, input_coverage)}
    return out
