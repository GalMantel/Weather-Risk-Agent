# Scoring decisions

## Why frequency, not risk scores
Our question is "how often does this hazard hit this hub?". FEMA NRI also publishes `*_RISKS` (Risk
Index) and `*_EALS` (expected annual loss), but those multiply hazard frequency by **population and
building value** and then rank counties nationally. In the first version this made big urban counties
score ~99 for almost every hazard: `severe_storm` was 84-100 for 11 of 12 hubs and inland Atlanta and
Dallas looked like hurricane hubs (about 52). Those numbers describe what is at stake in a county, not how often the
weather happens. So FEMA components now use the **annualized frequency fields** (`*_AFREQ`, expected
events per year in the county) of NRI v1.20.

## Fixed anchors
Every component is `clamp(value / full_scale, 0, 1) * 100`. Anchors are constants in
`backend/app/scoring/config.py`, never derived from the 12 hubs, so adding or removing a hub does not
change anyone's score. FEMA anchors are the ~95th percentile of each field across all 3,232 US counties
where the hazard applies (value > 0), rounded:

| Field | Meaning | Full scale (events/yr) |
|---|---|---|
| HRCN_AFREQ | hurricane | 0.25 |
| CFLD_AFREQ / IFLD_AFREQ | coastal / inland flood | 6 / 3.5 |
| WNTW_AFREQ / ISTM_AFREQ | winter weather / ice storm | 25 / 1.5 |
| TRND_AFREQ / HAIL_AFREQ / SWND_AFREQ | tornado / hail / strong wind | 0.9 / 8 / 6 |
| HWAV_AFREQ | heat wave | 18 |

History components (Open-Meteo, last 10 full calendar years) keep their own anchors, e.g. 30 snow
days/yr, 60 days/yr above 35 C. New: `gust_days` = days/yr with a daily max gust above 60 km/h, full
scale 30 (the 12 hubs range 5-28; ERA5 reanalysis smooths gusts, so true peaks are higher). It is
25% of `severe_storm`, next to tornado, hail and strong wind (25% each).

## Hazard formulas (exposure)
- **hurricane**: `HRCN_AFREQ` only. The old coastal flag was removed: it gave every coastal hub a flat
  bonus and hid real differences (Houston 0.18/yr vs New York 0.16/yr).
- **severe_storm**: tornado, hail, strong wind, gust days (25% each).
- **flood**: coastal + inland flood frequency (25% each), heavy-rain days (30%), max 1-day rain (20%).
- **winter**: snow, heavy-snow and cold days (25/25/15%), winter-weather and ice-storm frequency (25/10%).
- **heat**: hot days (40%), hot streak (30%), heat-wave frequency (30%).
- A blank NRI value means "hazard not applicable to this county" and counts as 0 events.

## Known limits
- NRI frequencies are **county-wide**. Large counties (Cook, Harris, Maricopa) see more events than a
  single point, so tornado frequency is higher there; Manhattan is tiny and scores ~0 for tornadoes.
- Scores are indices from fixed thresholds, not probabilities. "Current risk" (7-day forecast and NWS
  alerts) is unchanged and independent of these anchors.
- Stored scores carry `data_version`; the version was bumped to `v2` with this change and older rows
  are ignored and recomputed.
