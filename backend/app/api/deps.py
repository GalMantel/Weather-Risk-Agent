from __future__ import annotations

from typing import Iterator

from fastapi import Request
from sqlalchemy.orm import Session


def get_db(request: Request) -> Iterator[Session]:
    s = request.app.state.session_factory()
    try:
        yield s
    finally:
        s.close()


def trace_id_of(request: Request) -> str:
    return request.scope.get("state", {}).get("trace_id", "")
