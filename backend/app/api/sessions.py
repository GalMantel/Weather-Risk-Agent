from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.errors import ApiError
from app.api.schemas import MessageOut, SessionOut, TraceOut, TraceStepOut
from app.db.repositories import MessageRepo, SessionRepo, TraceRepo

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def trace_out(t) -> TraceOut:
    return TraceOut(trace_id=t.trace_id, session_id=t.session_id, started_at=t.started_at,
                    duration_ms=t.duration_ms, status=t.status,
                    steps=[TraceStepOut(**vars(x)) for x in t.steps])


def _require(s: Session, session_id: str) -> None:
    if SessionRepo(s).get(session_id) is None:
        raise ApiError(404, "session_not_found", f"Session {session_id} not found")


@router.get("", response_model=list[SessionOut])
def list_sessions(s: Session = Depends(get_db)):
    return [SessionOut(**vars(x)) for x in SessionRepo(s).list()]


@router.get("/{session_id}/messages", response_model=list[MessageOut])
def messages(session_id: str, s: Session = Depends(get_db)):
    _require(s, session_id)
    return [MessageOut(**vars(x)) for x in MessageRepo(s).all(session_id)]


@router.get("/{session_id}/traces", response_model=list[TraceOut])
def session_traces(session_id: str, s: Session = Depends(get_db)):
    _require(s, session_id)
    return [trace_out(t) for t in TraceRepo(s).for_session(session_id)]
