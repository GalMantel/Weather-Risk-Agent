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


NRI_FIELDS = ["HRCN_RISKS", "CFLD_RISKS", "IFLD_RISKS", "HWAV_RISKS", "TRND_RISKS",
              "HAIL_RISKS", "SWND_RISKS", "WNTW_RISKS", "ISTM_RISKS"]


def nri_for_county(fips: str, snapshot: dict[str, dict[str, str]] | None = None) -> dict | None:
    """0-100 percentile fields as floats for one county. Blank = hazard not applicable -> 0.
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
