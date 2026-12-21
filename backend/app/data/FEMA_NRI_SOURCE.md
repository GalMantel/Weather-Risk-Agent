# FEMA National Risk Index snapshot

`fema_nri_snapshot.csv` holds the 12 hub counties (all 465 columns of the county table).

- Source: FEMA National Risk Index, county table `NRI_Table_Counties.csv`
  - Landing page: https://hazards.fema.gov/nri/data-resources
  - Downloaded from: https://www.fema.gov/about/reports-and-data/openfema/nri/v120/NRI_Table_Counties.zip
- NRI version: 1.20.0 (December 2025 release)
- Download date: 2026-12-21
- Build: `python scripts/build_fema_snapshot.py NRI_Table_Counties.csv` keeps the hub counties
  (FIPS from `app/db/seed.py`) and fails if any is missing.

## Fields used (Hazard Type Risk Index Score, 0-100 national percentile; blank = hazard not applicable -> 0)

| Field | Hazard |
|---|---|
| HRCN_RISKS | Hurricane |
| CFLD_RISKS | Coastal flooding |
| IFLD_RISKS | Inland flooding (called "Riverine Flooding", `RFLD`, before v1.20) |
| WNTW_RISKS | Winter weather |
| ISTM_RISKS | Ice storm |
| TRND_RISKS | Tornado |
| HAIL_RISKS | Hail |
| SWND_RISKS | Strong wind |
| HWAV_RISKS | Heat wave |

County-level data used as a proxy for the hub point; it is not facility-specific.
