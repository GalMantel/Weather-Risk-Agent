"""Pure-ASGI middleware: per-request trace_id, X-Trace-Id header, access log."""
from __future__ import annotations

import time
import uuid

from starlette.datastructures import MutableHeaders

from app.observability.context import bind_trace, clear_context
from app.observability.logging import get_logger

log = get_logger("http")


class TraceMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        trace_id = str(uuid.uuid4())
        scope.setdefault("state", {})["trace_id"] = trace_id
        clear_context()
        bind_trace(trace_id)
        t0 = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                MutableHeaders(scope=message)["X-Trace-Id"] = trace_id
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            log.info("request", method=scope["method"], path=scope["path"], status=status["code"],
                     latency_ms=int((time.perf_counter() - t0) * 1000))
            clear_context()
