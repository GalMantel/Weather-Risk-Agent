"""Filter the FEMA NRI county table to the 12 hubs' counties.

Usage: python scripts/build_fema_snapshot.py path/to/NRI_Table_Counties.csv
Writes app/data/fema_nri_snapshot.csv and fails if any hub county FIPS is missing.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db.seed import HUBS  # noqa: E402

out = Path(__file__).resolve().parents[1] / "app" / "data" / "fema_nri_snapshot.csv"
wanted = {h[7] for h in HUBS}
with open(sys.argv[1], newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    rows = [r for r in reader if r["STCOFIPS"] in wanted]
    fields = reader.fieldnames
missing = wanted - {r["STCOFIPS"] for r in rows}
if missing:
    sys.exit(f"County FIPS not found in source: {sorted(missing)}")
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} rows to {out}")
