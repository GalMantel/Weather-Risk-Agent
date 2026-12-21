"""Request-scoped context (trace/session ids) bound into structlog."""
from __future__ import annotations

import structlog


def bind_trace(trace_id: str) -> None:
    structlog.contextvars.bind_contextvars(trace_id=trace_id)


def bind_session(session_id: str) -> None:
    structlog.contextvars.bind_contextvars(session_id=session_id)


def clear_context() -> None:
    structlog.contextvars.clear_contextvars()


def current_trace_id() -> str | None:
    return structlog.contextvars.get_contextvars().get("trace_id")
