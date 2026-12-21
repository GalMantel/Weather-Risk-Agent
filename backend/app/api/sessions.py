from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.errors import ApiError
from app.auth import User, current_user
from app.api.schemas import MessageOut, SessionOut, TraceOut, TraceStepOut
from app.db.repositories import MessageRepo, SessionRepo, TraceRepo

router = APIRouter(prefix="/api/sessions", tags=["sessions"], dependencies=[Depends(current_user)])


def trace_out(t) -> TraceOut:
    return TraceOut(trace_id=t.trace_id, session_id=t.session_id, started_at=t.started_at,
                    duration_ms=t.duration_ms, status=t.status,
                    steps=[TraceStepOut(**vars(x)) for x in t.steps])


def can_access(user: User, owner: str | None) -> bool:
    """Admins see everything; users see their own sessions and legacy unowned ones."""
    return user.is_admin or owner is None or owner == user.username


def require_session(s: Session, session_id: str, user: User) -> None:
    sess = SessionRepo(s).get(session_id)
    # 404 (not 403) for someone else's session, so ids are not confirmed to exist.
    if sess is None or not can_access(user, sess.username):
        raise ApiError(404, "session_not_found", f"Session {session_id} not found")


@router.get("", response_model=list[SessionOut])
def list_sessions(s: Session = Depends(get_db), user: User = Depends(current_user)):
    return [SessionOut(**vars(x)) for x in SessionRepo(s).list(None if user.is_admin else user.username)]


@router.get("/{session_id}/messages", response_model=list[MessageOut])
def messages(session_id: str, s: Session = Depends(get_db), user: User = Depends(current_user)):
    require_session(s, session_id, user)
    return [MessageOut(**vars(x)) for x in MessageRepo(s).all(session_id)]


@router.get("/{session_id}/traces", response_model=list[TraceOut])
def session_traces(session_id: str, s: Session = Depends(get_db), user: User = Depends(current_user)):
    require_session(s, session_id, user)
    return [trace_out(t) for t in TraceRepo(s).for_session(session_id)]
