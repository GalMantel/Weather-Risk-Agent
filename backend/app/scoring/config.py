"""Single place to tune scoring: weights, full-scale anchors, bands, alert mappings.

Every component score is clamp(value / full_scale, 0, 1) * 100 (fixed anchors, never
min-max across hubs). FEMA NRI *_RISKS fields are already 0-100 and used as-is.
"""
HAZARDS = ("winter", "hurricane", "flood", "heat", "severe_storm")

# component key -> (source, weight, full_scale). source: metric | nri | flag
# metric = derived from 10y Open-Meteo history; nri = FEMA NRI field (0-100);
# flag = hub attribute (0/1).
EXPOSURE_COMPONENTS: dict[str, dict[str, tuple[str, float, float | None]]] = {
    "winter": {
        "snow_days": ("metric", 0.25, 30),          # days/yr with >=1 cm snow
        "heavy_snow_days": ("metric", 0.25, 5),     # days/yr with >=10 cm snow
        "cold_days": ("metric", 0.15, 30),          # days/yr tmin < -10 C
        "WNTW_RISKS": ("nri", 0.25, None),
        "ISTM_RISKS": ("nri", 0.10, None),
    },
    "hurricane": {
        "HRCN_RISKS": ("nri", 0.70, None),
        "coastal": ("flag", 0.30, 1),
    },
    "flood": {
        "CFLD_RISKS": ("nri", 0.25, None),
        "IFLD_RISKS": ("nri", 0.25, None),
        "heavy_rain_days": ("metric", 0.30, 4),     # days/yr precip >= 50 mm
        "max_1day_precip": ("metric", 0.20, 150),   # mm
    },
    "heat": {
        "hot_days": ("metric", 0.40, 60),           # days/yr tmax > 35 C
        "hot_streak": ("metric", 0.30, 30),         # longest run of days > 35 C
        "HWAV_RISKS": ("nri", 0.30, None),
    },
    "severe_storm": {
        "TRND_RISKS": ("nri", 0.40, None),
        "HAIL_RISKS": ("nri", 0.30, None),
        "SWND_RISKS": ("nri", 0.30, None),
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
