from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(request: Request):
    st = request.app.state
    try:
        with st.session_factory() as s:
            s.execute(text("SELECT 1"))
        db = "ok"
    except Exception:
        db = "error"
    llm = st.llm
    if llm is None:
        llm_s = "unavailable"
    else:
        names = [f"{p.name}:{getattr(p, 'model', '')}".rstrip(":") for p in llm.providers]
        llm_s = " -> ".join(names) if len(names) > 1 else f"{names[0]} (no fallback)"
    body = HealthOut(status="ok" if db == "ok" and llm else "degraded", db=db, llm=llm_s,
                     scheduler=st.scheduler is not None)
    return JSONResponse(body.model_dump(), status_code=200 if db == "ok" else 503)
