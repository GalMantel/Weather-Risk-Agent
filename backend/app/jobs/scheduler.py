"""In-process APScheduler. Single-instance only: running 2 instances would double-run the job."""
from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.db.session import session_scope
from app.jobs.recompute import recompute_all
from app.observability.logging import get_logger
from app.scoring.service import ScoreContext

log = get_logger("scheduler")


async def run_recompute(app) -> dict | None:
    """Run one recompute under the app-wide lock (shared with the webhook)."""
    lock = app.state.recompute_lock
    if lock.locked():
        log.info("recompute_already_running")
        return None
    async with lock:
        with session_scope(app.state.session_factory) as s:
            ctx = ScoreContext(session=s, settings=app.state.settings, http=app.state.http)
            return await recompute_all(ctx)


def start_scheduler(app) -> AsyncIOScheduler:
    sched = AsyncIOScheduler(timezone="UTC")

    async def _job():
        try:
            await run_recompute(app)
        except Exception:
            log.exception("scheduled_recompute_failed")

    sched.add_job(_job, CronTrigger(hour=app.state.settings.schedule_cron_hour_utc, minute=0),
                  id="recompute", max_instances=1, coalesce=True)
    sched.start()
    return sched
