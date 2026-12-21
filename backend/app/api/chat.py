from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_db, trace_id_of
from app.api.errors import ApiError
from app.api.sessions import can_access
from app.auth import User, current_user
from app.api.schemas import ChatRequest, ChatResponse, ErrorOut, TraceStepOut
from app.db.repositories import SessionRepo, TraceRepo
from app.observability.context import bind_session
from app.observability.logging import get_logger
from app.scoring.service import ScoreContext

router = APIRouter(prefix="/api", tags=["chat"])
log = get_logger("chat")


@router.post("/chat", response_model=ChatResponse,
             responses={429: {"model": ErrorOut}, 503: {"model": ErrorOut}, 504: {"model": ErrorOut}})
async def chat(body: ChatRequest, request: Request, s: Session = Depends(get_db),
               user: User = Depends(current_user)):
    st = request.app.state
    wait = st.rate_limiter.check(user.username)
    if wait:
        raise ApiError(429, "rate_limited", f"Too many questions. Try again in {int(wait) + 1}s.")
    trace_id = trace_id_of(request) or str(uuid.uuid4())
    session_id = str(body.session_id or uuid.uuid4())
    bind_session(session_id)
    if st.llm is None:
        raise ApiError(503, "llm_unavailable",
                       "No LLM provider is configured. Set ANTHROPIC_API_KEY and/or OPENAI_API_KEY.")
    existing = SessionRepo(s).get(session_id)
    if existing is None:
        # Create it here (not in the agent) so the session is owned by the caller.
        SessionRepo(s).create(title=body.message[:60], session_id=session_id, username=user.username)
    elif not can_access(user, existing.username):
        raise ApiError(404, "session_not_found", f"Session {session_id} not found")
    log.debug("chat_message", message=body.message)  # content only at debug level
    ctx = ScoreContext(session=s, settings=st.settings, http=st.http)
    try:
        result = await asyncio.wait_for(
            st.run_agent(session_id, body.message, ctx, st.llm, trace_id=trace_id),
            timeout=st.settings.agent_deadline_s)
    except asyncio.TimeoutError:
        TraceRepo(s).finish(trace_id, int(st.settings.agent_deadline_s * 1000), "error")
        raise ApiError(504, "agent_timeout", "The analysis took too long. Try a narrower question.")
    if result.error:
        raise ApiError(503, "llm_unavailable", result.response.answer)
    trace = TraceRepo(s).get(result.trace_id)
    steps = [TraceStepOut(**vars(x)) for x in (trace.steps if trace else [])]
    for x in steps:
        log.info("agent_step", seq=x.seq, type=x.type, name=x.name, provider=x.provider,
                 latency_ms=x.latency_ms, tokens_in=x.tokens_in, tokens_out=x.tokens_out,
                 error=x.error)
    return ChatResponse(session_id=session_id, trace_id=result.trace_id, response=result.response,
                        steps=steps, provider_used=result.provider_used)
