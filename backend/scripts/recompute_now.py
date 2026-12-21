"""Recompute and store scores for all hubs, then print hub x hazard x score x coverage.

Run from backend/:  python scripts/recompute_now.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.repositories import HubRepo, ScoreRepo  # noqa: E402
from app.db.seed import seed_hubs  # noqa: E402
from app.db.session import make_engine, make_session_factory  # noqa: E402
from app.jobs.recompute import recompute_all  # noqa: E402
from app.scoring import engine, service  # noqa: E402
from app.scoring.service import ScoreContext  # noqa: E402


def cov_str(c: dict) -> str:
    return "ok" if not (c.get("missing") or c.get("stale")) else \
        f"missing={c.get('missing')} stale={c.get('stale')}"


async def main() -> None:
    settings = get_settings()
    eng = make_engine(settings.database_url)
    Base.metadata.create_all(eng)
    S = make_session_factory(eng)
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as http:
        with S() as s:
            seed_hubs(s)
            ctx = ScoreContext(session=s, settings=settings, http=http)
            summary = await recompute_all(ctx)
            s.commit()
            print("recompute summary:", summary)
            repo = ScoreRepo(s)
            for kind in ("exposure", "current"):
                print(f"\n=== {kind.upper()} ===")
                print(f"{'hub':12}{'hazard':14}{'score':>7} {'band':10} data_coverage")
                for h in HubRepo(s).list():
                    for hz in (*engine.HAZARDS, "composite"):
                        r = repo.latest(h.id, kind, hz)
                        if r is None:
                            print(f"{h.slug:12}{hz:14}{'-':>7} {'-':10} NOT STORED")
                        else:
                            print(f"{h.slug:12}{hz:14}{r.score:7.1f} {r.band:10} {cov_str(r.data_coverage)}")


asyncio.run(main())
