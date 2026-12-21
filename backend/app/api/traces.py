from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.errors import ApiError
from app.api.schemas import TraceOut
from app.api.sessions import can_access, trace_out
from app.auth import User, current_user
from app.db.repositories import SessionRepo, TraceRepo

router = APIRouter(prefix="/api/traces", tags=["traces"], dependencies=[Depends(current_user)])


@router.get("/{trace_id}", response_model=TraceOut)
def get_trace(trace_id: str, s: Session = Depends(get_db), user: User = Depends(current_user)):
    t = TraceRepo(s).get(trace_id)
    sess = SessionRepo(s).get(t.session_id) if t and t.session_id else None
    if t is None or (sess is not None and not can_access(user, sess.username)):
        raise ApiError(404, "trace_not_found", f"Trace {trace_id} not found")
    return trace_out(t)
