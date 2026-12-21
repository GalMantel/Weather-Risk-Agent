"""Trace recorder helpers: record non-agent work (jobs) and convert traces for the API."""
from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy.orm import Session

from app.db.repositories import TraceRepo


class JobTrace:
    """Records steps of a background job as a trace (session_id=None)."""

    def __init__(self, s: Session, trace_id: str | None = None):
        self.repo = TraceRepo(s)
        self.trace_id = trace_id or str(uuid.uuid4())
        self.t0 = time.perf_counter()
        self.failed = False
        self.repo.start(self.trace_id, None)

    @contextmanager
    def step(self, kind: str, name: str, input: Any = None) -> Iterator[dict]:
        out: dict = {}
        t = time.perf_counter()
        try:
            yield out
        except Exception as e:
            self.failed = True
            self.repo.add_step(self.trace_id, "error", name, input=input, output=out or None,
                               latency_ms=int((time.perf_counter() - t) * 1000),
                               error=f"{type(e).__name__}: {e}")
            raise
        self.repo.add_step(self.trace_id, kind, name, input=input, output=out or None,
                           latency_ms=int((time.perf_counter() - t) * 1000))

    def finish(self) -> None:
        self.repo.finish(self.trace_id, int((time.perf_counter() - self.t0) * 1000),
                         "error" if self.failed else "ok")
