"""Recompute current-risk scores for all hubs, store them, and raise alerts on change."""
from __future__ import annotations

from app.db.models import utcnow
from app.db.repositories import AlertRepo, HubRepo, ScoreRepo
from app.jobs.alerting import deliver, in_cooldown, should_alert
from app.observability.logging import get_logger
from app.observability.recorder import JobTrace
from app.scoring import service
from app.scoring.service import ScoreContext

log = get_logger("recompute")


async def recompute_all(ctx: ScoreContext) -> dict:
    """Idempotent. Exposure scores are only computed for hubs that have none yet; current-risk
    scores are recomputed every run. Degraded results (missing inputs) are not stored and
    never alert, so a data outage can't fake a score change."""
    s, settings = ctx.session, ctx.settings
    trace = JobTrace(s)
    scores, alerts_repo = ScoreRepo(s), AlertRepo(s)
    summary = {"trace_id": trace.trace_id, "hubs": 0, "skipped": [], "alerts": 0, "delivered": 0,
               "suppressed": 0}
    try:
        for hub in HubRepo(s).list():
            summary["hubs"] += 1
            with trace.step("tool", "recompute_hub", {"hub": hub.slug}) as out:
                await service.get_scores(hub, "exposure", ctx)  # computes only if absent
                prev = {h: scores.latest(hub.id, "current", h) for h in (*service.engine.HAZARDS, "composite")}
                res = await service.compute_hub(hub, "current", ctx, store=False)
                new = res["scores"]
                if any(r["data_coverage"].get("missing") for r in new.values()):
                    summary["skipped"].append(hub.slug)
                    out["skipped"] = "missing inputs"
                    continue
                for hazard, r in new.items():
                    scores.add(hub.id, "current", hazard, r["score"], r["band"], r["components"],
                               r["data_coverage"], service.DATA_VERSION)
                    p = prev.get(hazard)
                    if should_alert(p.score if p else None, p.band if p else None, r["score"],
                                    r["band"], settings.alert_threshold):
                        if in_cooldown(alerts_repo.latest_for(hub.id, hazard), utcnow(),
                                       settings.alert_cooldown_h):
                            summary["suppressed"] += 1
                            continue
                        a = alerts_repo.add(hub.id, hazard, p.score if p else None, r["score"])
                        summary["alerts"] += 1
                        if await deliver(ctx.http, alerts_repo, a, settings.alert_webhook_url, hub.slug,
                                         settings.webhook_secret):
                            summary["delivered"] += 1
                out["alerts"] = summary["alerts"]
    finally:
        trace.finish()
    log.info("recompute_done", **{k: v for k, v in summary.items() if k != "skipped"},
             skipped=len(summary["skipped"]))
    return summary
