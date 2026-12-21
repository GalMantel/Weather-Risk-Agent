"""Fetch + cache 10y Open-Meteo daily history for all hubs and print what was stored.

Run from backend/:  python scripts/fetch_history.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.data import open_meteo  # noqa: E402
from app.db.repositories import CacheRepo, HubRepo  # noqa: E402
from app.db.seed import seed_hubs  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.session import make_engine, make_session_factory  # noqa: E402
from app.scoring import engine as scoring  # noqa: E402


async def main() -> None:
    eng = make_engine(get_settings().database_url)
    Base.metadata.create_all(eng)
    S = make_session_factory(eng)
    start, end = open_meteo.baseline_range()
    print(f"baseline {start} .. {end}")
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as http:
        with S() as s:
            seed_hubs(s)
            hubs = HubRepo(s).list()
            print(f"{'hub':12} {'rows':>5} {'nulls':>5} {'cached':>6} {'tmax_max':>8} {'tmin_min':>8} "
                  f"{'precip_mm/yr':>12} {'snow_cm/yr':>10}  metrics")
            for h in hubs:
                try:
                    daily, meta = await open_meteo.fetch_archive(http, CacheRepo(s), h.lat, h.lon, start, end)
                except Exception as e:  # noqa: BLE001
                    print(f"{h.slug:12} FAILED {type(e).__name__}: {e}")
                    continue
                n = len(daily["time"])
                nulls = sum(v is None for k in daily if k != "time" for v in daily[k])
                f = lambda k: [v for v in daily[k] if v is not None]  # noqa: E731
                years = n / 365.25
                print(f"{h.slug:12} {n:5d} {nulls:5d} {str(meta['cached']):>6} "
                      f"{max(f('temperature_2m_max')):8.1f} {min(f('temperature_2m_min')):8.1f} "
                      f"{sum(f('precipitation_sum')) / years:12.0f} {sum(f('snowfall_sum')) / years:10.0f}  "
                      f"{scoring.climate_metrics(daily)}")
                await asyncio.sleep(1)  # be polite to the free API


asyncio.run(main())
