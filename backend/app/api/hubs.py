from __future__ import annotations

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.errors import ApiError
from app.auth import current_user
from app.api.schemas import HubOut, ScoreHazard, ScoreOut
from app.db.models import utcnow
from app.db.repositories import HubRepo, ScoreDTO, ScoreRepo

router = APIRouter(prefix="/api/hubs", tags=["hubs"], dependencies=[Depends(current_user)])


def score_out(d: ScoreDTO | None) -> ScoreOut | None:
    if d is None:
        return None
    return ScoreOut(kind=d.kind, hazard=d.hazard, score=d.score, band=d.band, components=d.components,
                    data_coverage=d.data_coverage, computed_at=d.computed_at)


@router.get("", response_model=list[HubOut])
def list_hubs(s: Session = Depends(get_db)):
    scores = ScoreRepo(s)
    exp = scores.latest_for_all_hubs("exposure", "composite")
    cur = scores.latest_for_all_hubs("current", "composite")
    out = []
    for h in HubRepo(s).list():
        d = {k: v for k, v in vars(h).items() if k != "county_fips"}
        out.append(HubOut(**d, exposure=score_out(exp.get(h.id)), current=score_out(cur.get(h.id))))
    return out


@router.get("/{hub_id}/scores", response_model=list[ScoreOut])
def hub_scores(hub_id: int, hazard: ScoreHazard = "composite",
               kind: Literal["exposure", "current"] = "current",
               days: int = Query(30, ge=1, le=365), s: Session = Depends(get_db)):
    if HubRepo(s).get(hub_id) is None:
        raise ApiError(404, "hub_not_found", f"Hub {hub_id} not found")
    since = utcnow() - timedelta(days=days)
    return [score_out(x) for x in ScoreRepo(s).history(hub_id, kind, hazard, since)]
