"""Single place to tune scoring: weights, full-scale anchors, bands, alert mappings.

Every component score is clamp(value / full_scale, 0, 1) * 100 with FIXED anchors (never
min-max across hubs, so a hub's score does not depend on the other hubs).

Why frequency, not risk: FEMA NRI `*_RISKS` / `*_EALS` fold in population and building value, so
big urban counties score ~99 for almost every hazard. We want how often the hazard happens at the
hub, so FEMA components use the annualized frequency fields `*_AFREQ` (expected events per year
in the county). Their full-scale anchors are the ~95th percentile across all 3,232 US counties
where the hazard applies in NRI v1.20 (computed once, rounded): see docs/scoring-decisions.md.
"""
HAZARDS = ("winter", "hurricane", "flood", "heat", "severe_storm")

# component key -> (source, weight, full_scale). source: metric | nri | flag
# metric = derived from 10y Open-Meteo history; nri = FEMA NRI *_AFREQ field (events/yr);
# flag = hub attribute (0/1). Weights per hazard sum to 1.
EXPOSURE_COMPONENTS: dict[str, dict[str, tuple[str, float, float | None]]] = {
    "winter": {
        "snow_days": ("metric", 0.25, 30),          # days/yr with >=1 cm snow
        "heavy_snow_days": ("metric", 0.25, 5),     # days/yr with >=10 cm snow
        "cold_days": ("metric", 0.15, 30),          # days/yr tmin < -10 C
        "WNTW_AFREQ": ("nri", 0.25, 25),            # winter-weather events/yr (US p95 ~25.5)
        "ISTM_AFREQ": ("nri", 0.10, 1.5),           # ice-storm events/yr (US p95 ~1.55)
    },
    "hurricane": {
        "HRCN_AFREQ": ("nri", 1.00, 0.25),          # hurricanes/yr (US p95 ~0.25; Miami-Dade 0.31)
    },
    "flood": {
        "CFLD_AFREQ": ("nri", 0.25, 6),             # coastal-flood events/yr (US p95 ~5.95)
        "IFLD_AFREQ": ("nri", 0.25, 3.5),           # inland-flood events/yr (US p95 ~3.5)
        "heavy_rain_days": ("metric", 0.30, 4),     # days/yr precip >= 50 mm
        "max_1day_precip": ("metric", 0.20, 150),   # mm
    },
    "heat": {
        "hot_days": ("metric", 0.40, 60),           # days/yr tmax > 35 C
        "hot_streak": ("metric", 0.30, 30),         # longest run of days > 35 C
        "HWAV_AFREQ": ("nri", 0.30, 18),            # heat-wave events/yr (US p95 ~18.0)
    },
    "severe_storm": {
        "TRND_AFREQ": ("nri", 0.25, 0.9),           # tornado events/yr (US p95 ~0.87)
        "HAIL_AFREQ": ("nri", 0.25, 8),             # hail events/yr (US p95 ~8.2)
        "SWND_AFREQ": ("nri", 0.25, 6),             # strong-wind events/yr (US p95 ~6.2)
        "gust_days": ("metric", 0.25, 30),          # days/yr with gust > 60 km/h (Open-Meteo)
    },
}

COMPOSITE_WEIGHTS = {"winter": 0.25, "hurricane": 0.15, "flood": 0.25, "heat": 0.15,
                     "severe_storm": 0.20}

# Current-risk forecast anchors: hazard -> (forecast key, full_scale)
FORECAST_ANCHORS = {
    "winter": ("snow_7d_cm", 30),
    "flood": ("max_1day_precip_mm", 100),
    "heat": ("max_tmax_c", 43),
    "severe_storm": ("max_gust_kmh", 100),
}  # hurricane: NWS alerts only (documented limitation)

ALERT_SEVERITY_SCORE = {"Extreme": 100, "Severe": 70, "Moderate": 40, "Minor": 15}

# lowercase keyword in NWS event name -> hazard (first match wins)
ALERT_KEYWORDS = [
    ("hurricane", "hurricane"), ("tropical storm", "hurricane"), ("storm surge", "hurricane"),
    ("tornado", "severe_storm"), ("severe thunderstorm", "severe_storm"),
    ("high wind", "severe_storm"), ("extreme wind", "severe_storm"),
    ("flash flood", "flood"), ("flood", "flood"),
    ("excessive heat", "heat"), ("heat advisory", "heat"), ("extreme heat", "heat"),
    ("winter", "winter"), ("blizzard", "winter"), ("ice storm", "winter"),
    ("snow", "winter"), ("freeze", "winter"), ("wind chill", "winter"),
]

BANDS = [(25, "Low"), (50, "Moderate"), (75, "High")]  # >=75 Severe
TOP_BAND = "Severe"

HEAT_THRESHOLD_C = 35.0
COLD_THRESHOLD_C = -10.0
HEAVY_RAIN_MM = 50.0
SNOW_DAY_CM = 1.0
HEAVY_SNOW_CM = 10.0
GUST_DAY_KMH = 60.0
