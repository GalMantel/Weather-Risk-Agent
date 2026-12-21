"""Warm the cache and exposure scores for all hubs (run once before a demo or deploy).

Run from backend/:  python scripts/prewarm.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.seed import seed_hubs  # noqa: E402
from app.db.session import make_engine, make_session_factory  # noqa: E402
from app.jobs.prewarm import prewarm  # noqa: E402


async def main() -> int:
    settings = get_settings()
    eng = make_engine(settings.database_url)
    if str(eng.url).startswith("sqlite"):
        Base.metadata.create_all(eng)
    factory = make_session_factory(eng)
    with factory() as s:
        seed_hubs(s)
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as http:
        res = await prewarm(factory, settings, http)
    print(f"warm: {len(res['warm'])}/12   failed: {res['failed'] or 'none'}")
    return 1 if res["failed"] else 0


sys.exit(asyncio.run(main()))
