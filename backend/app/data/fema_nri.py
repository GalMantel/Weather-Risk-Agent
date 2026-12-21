"""Loader for the bundled FEMA NRI county snapshot (no network at runtime)."""
from __future__ import annotations

import csv
from pathlib import Path

SNAPSHOT = Path(__file__).with_name("fema_nri_snapshot.csv")


def load_snapshot(path: Path = SNAPSHOT) -> dict[str, dict[str, str]]:
    """Map county FIPS -> row. Raises FileNotFoundError with build instructions if absent."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path} missing. Run `python scripts/build_fema_snapshot.py` (see FEMA_NRI_SOURCE.md).")
    with path.open(newline="", encoding="utf-8") as f:
        return {row["STCOFIPS"]: row for row in csv.DictReader(f)}


# Annualized FREQUENCY fields (expected events per year in the county), not the *_RISKS /
# *_EALS fields: those fold in population and building value, which saturates big urban counties.
NRI_FIELDS = ["HRCN_AFREQ", "CFLD_AFREQ", "IFLD_AFREQ", "HWAV_AFREQ", "TRND_AFREQ",
              "HAIL_AFREQ", "SWND_AFREQ", "WNTW_AFREQ", "ISTM_AFREQ"]


def nri_for_county(fips: str, snapshot: dict[str, dict[str, str]] | None = None) -> dict | None:
    """Annualized-frequency fields (events/yr) as floats for one county. Blank = hazard not applicable -> 0.
    Returns None when the county (or the snapshot file) is unavailable."""
    try:
        snap = snapshot if snapshot is not None else load_snapshot()
    except FileNotFoundError:
        return None
    row = snap.get(fips)
    if row is None:
        return None
    out = {}
    for k in NRI_FIELDS:
        v = (row.get(k) or "").strip()
        try:
            out[k] = float(v) if v else 0.0
        except ValueError:
            out[k] = 0.0
    return out
