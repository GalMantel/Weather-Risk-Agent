from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.errors import ApiError
from app.auth import current_user
from app.api.schemas import AlertOut, RecomputeOut
from app.db.repositories import AlertRepo, HubRepo
from app.jobs.scheduler import run_recompute

router = APIRouter(prefix="/api", tags=["alerts"])


@router.get("/alerts", response_model=list[AlertOut], dependencies=[Depends(current_user)])
def alerts(limit: int = Query(50, ge=1, le=200), s: Session = Depends(get_db)):
    hubs = {h.id: h for h in HubRepo(s).list()}
    return [AlertOut(**vars(a), hub_slug=getattr(hubs.get(a.hub_id), "slug", None),
                     hub_name=getattr(hubs.get(a.hub_id), "name", None))
            for a in AlertRepo(s).recent(limit)]


@router.post("/webhooks/recompute", response_model=RecomputeOut)
async def recompute(request: Request, x_webhook_secret: str = Header("")):
    expected = request.app.state.settings.webhook_secret
    if not expected or not hmac.compare_digest(x_webhook_secret.encode(), expected.encode()):
        raise ApiError(401, "unauthorized", "Missing or invalid X-Webhook-Secret header")
    res = await run_recompute(request.app)
    if res is None:
        return RecomputeOut(status="already_running")
    return RecomputeOut(status="completed", **res)
