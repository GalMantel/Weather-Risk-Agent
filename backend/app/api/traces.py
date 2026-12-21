from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.errors import ApiError
from app.api.schemas import TraceOut
from app.api.sessions import trace_out
from app.db.repositories import TraceRepo

router = APIRouter(prefix="/api/traces", tags=["traces"])


@router.get("/{trace_id}", response_model=TraceOut)
def get_trace(trace_id: str, s: Session = Depends(get_db)):
    t = TraceRepo(s).get(trace_id)
    if t is None:
        raise ApiError(404, "trace_not_found", f"Trace {trace_id} not found")
    return trace_out(t)
