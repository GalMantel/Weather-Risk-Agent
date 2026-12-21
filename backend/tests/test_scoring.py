from app.scoring import engine
from app.scoring.normalise import band, linear
from app.scoring.hazards import alert_hazard

from app.scoring.config import EXPOSURE_COMPONENTS

# every FEMA frequency field at exactly half of its full-scale anchor -> each component scores 50
NRI = {k: fs / 2 for comps in EXPOSURE_COMPONENTS.values()
       for k, (src, _w, fs) in comps.items() if src == "nri"}


def test_linear_and_band():
    assert linear(15, 30) == 50 and linear(99, 30) == 100 and linear(-1, 30) == 0
    assert [band(x) for x in (0, 24.9, 25, 50, 75, 100)] == ["Low", "Low", "Moderate", "High", "Severe", "Severe"]


def test_climate_metrics():
    days = 730
    daily = {"time": list(range(days)),
             "snowfall_sum": [12.0 if i < 10 else 0.0 for i in range(days)],
             "temperature_2m_min": [-15.0 if i < 20 else 5.0 for i in range(days)],
             "temperature_2m_max": [40.0 if 100 <= i < 105 else 20.0 for i in range(days)],
             "precipitation_sum": [60.0 if i == 3 else 1.0 for i in range(days)]}
    m = engine.climate_metrics(daily)
    yrs = days / 365.25
    assert round(m["snow_days"], 3) == round(10 / yrs, 3) and m["heavy_snow_days"] == m["snow_days"]
    assert m["hot_streak"] == 5 and m["max_1day_precip"] == 60 and m["heavy_rain_days"] > 0


def test_exposure_golden():
    metrics = {"snow_days": 15, "heavy_snow_days": 2.5, "cold_days": 15}
    r = engine.compute_exposure(metrics, NRI, False)["winter"]
    # .25*50 + .25*50 + .15*50 + .25*50 + .10*50 = 50
    assert r["score"] == 50.0 and r["band"] == "High"
    assert r["data_coverage"]["missing"] == []


def test_hurricane_is_pure_frequency_and_ignores_coastal_flag():
    def hur(freq, coastal):
        return engine.compute_exposure({}, {**NRI, "HRCN_AFREQ": freq}, coastal)["hurricane"]["score"]
    assert hur(0.305, True) == 100.0                     # Miami-Dade 0.305/yr -> clamped at full scale
    assert hur(0.1836, True) == round(0.1836 / 0.25 * 100, 2)   # Harris (Houston)
    assert hur(0.1553, True) < hur(0.1836, True)         # New York below Houston
    assert hur(0.038, False) < 20                        # Fulton (Atlanta): occasional remnants only
    assert hur(0.1, True) == hur(0.1, False)             # no coastal bonus
    assert hur(0.0, True) == 0.0


def test_missing_inputs_lowers_confidence_and_renormalises():
    out = engine.compute_exposure(None, NRI, False)
    assert "winter.snow_days" in out["winter"]["data_coverage"]["missing"]
    assert engine.confidence(out["winter"]["data_coverage"]) == "low"
    assert out["winter"]["score"] == 50.0  # NRI-only components renormalised
    assert engine.confidence({"missing": [], "stale": ["x"]}) == "medium"
    assert engine.confidence({"missing": [], "stale": []}) == "high"


def test_composite_weights():
    out = engine.compute_exposure({}, {k: 100.0 for k in NRI}, True)
    assert out["hurricane"]["score"] == 100.0
    assert 0 < out["composite"]["score"] <= 100


def test_current_max_of_forecast_and_alert():
    fc = {"snow_7d_cm": 15, "max_1day_precip_mm": 10, "max_tmax_c": 20, "max_gust_kmh": 20}
    alerts = [{"event": "Winter Storm Warning", "severity": "Severe"},
              {"event": "Hurricane Warning", "severity": "Extreme"}]
    out = engine.compute_current(fc, alerts)
    assert out["winter"]["score"] == 70  # alert 70 > forecast 50
    assert out["hurricane"]["score"] == 100
    assert out["composite"]["score"] == 100 and out["composite"]["components"]["top_hazard"] == "hurricane"


def test_current_alert_source_failure_is_missing():
    out = engine.compute_current({"snow_7d_cm": 0}, None)
    assert "nws_alerts" in " ".join(out["winter"]["data_coverage"]["missing"])


def test_alert_mapping():
    assert alert_hazard("Flash Flood Warning") == "flood"
    assert alert_hazard("Severe Thunderstorm Watch") == "severe_storm"
    assert alert_hazard("Excessive Heat Warning") == "heat"
    assert alert_hazard("Dense Fog Advisory") is None


# --- component status: "used" xor "missing" -------------------------------------------------

def _statuses(res: dict) -> tuple[set, set]:
    comps = res["components"]
    used = {k for k, c in comps.items() if c["status"] == "used"}
    missing = {k for k, c in comps.items() if c["status"] == "missing"}
    return used, missing


def test_winter_component_is_used_or_missing_never_both():
    from app.scoring.config import EXPOSURE_COMPONENTS
    from app.scoring.hazards import exposure_hazard
    metrics = {"snow_days": 20.0, "heavy_snow_days": 1.0}      # cold_days absent
    nri = {"WNTW_AFREQ": 12.5}                                 # ISTM_AFREQ absent
    r = exposure_hazard("winter", metrics, nri, coastal=False)
    used, missing = _statuses(r)
    assert used == {"snow_days", "heavy_snow_days", "WNTW_AFREQ"}
    assert missing == {"cold_days", "ISTM_AFREQ"}
    assert not used & missing
    assert used | missing == set(EXPOSURE_COMPONENTS["winter"])   # every component accounted for
    assert set(r["missing"]) == missing                           # coverage list matches statuses
    for k in missing:                                             # missing components carry no value
        assert "value" not in r["components"][k] and "score" not in r["components"][k]
    for k in used:
        assert "value" in r["components"][k]


def test_missing_components_do_not_affect_score_but_are_listed():
    from app.scoring.hazards import exposure_hazard
    full = exposure_hazard("winter", {"snow_days": 30, "heavy_snow_days": 3, "cold_days": 30},
                           {"WNTW_AFREQ": 12.5, "ISTM_AFREQ": 0.75}, False)
    nri_only = exposure_hazard("winter", None, {"WNTW_AFREQ": 12.5, "ISTM_AFREQ": 0.75}, False)
    assert nri_only["score"] == 50.0                              # renormalised over used weights
    assert set(nri_only["missing"]) == {"snow_days", "heavy_snow_days", "cold_days"}
    assert not (_statuses(full)[1])                               # nothing missing when all present


def test_all_hazards_partition_components_for_every_input_combination():
    from app.scoring.config import EXPOSURE_COMPONENTS, HAZARDS
    from app.scoring.hazards import exposure_hazard
    for hz in HAZARDS:
        for metrics, nri in ((None, None), ({}, {}), (None, {"HRCN_AFREQ": 0.1, "TRND_AFREQ": 0.5})):
            r = exposure_hazard(hz, metrics, nri, coastal=True)
            used, missing = _statuses(r)
            assert not used & missing and used | missing == set(EXPOSURE_COMPONENTS[hz])
            assert set(r["missing"]) == missing


def test_rank_hubs_coverage_is_qualified_per_hub():
    from app.agent.tools import _merge_cov
    cov = _merge_cov([{"missing": ["winter.cold_days"]}, {"missing": []}], ["chicago", "denver"])
    assert cov["missing"] == ["chicago:winter.cold_days"]         # denver is not implicated


def test_severe_storm_has_gust_days_component_from_open_meteo_history():
    daily = {"time": list(range(730)), "wind_gusts_10m_max": [70.0 if i < 60 else 20.0 for i in range(730)]}
    m = engine.climate_metrics(daily)
    assert round(m["gust_days"], 2) == round(60 / (730 / 365.25), 2)     # days/yr above 60 km/h
    r = engine.compute_exposure(m, NRI, False)["severe_storm"]
    assert r["components"]["gust_days"]["status"] == "used"
    assert r["components"]["gust_days"]["full_scale"] == 30
    no_gust = engine.compute_exposure({}, NRI, False)["severe_storm"]
    assert "gust_days" in no_gust["data_coverage"]["missing"] or "severe_storm.gust_days" in no_gust["data_coverage"]["missing"]


def test_scores_use_frequency_so_urban_counties_do_not_saturate():
    # same frequencies, any population: score depends only on events/yr
    lo = engine.compute_exposure({}, {**NRI, "TRND_AFREQ": 0.1, "HAIL_AFREQ": 1, "SWND_AFREQ": 1}, False)["severe_storm"]["score"]
    hi = engine.compute_exposure({}, {**NRI, "TRND_AFREQ": 0.9, "HAIL_AFREQ": 8, "SWND_AFREQ": 6}, False)["severe_storm"]["score"]
    assert hi > lo + 30
