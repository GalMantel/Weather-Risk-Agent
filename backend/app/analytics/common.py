from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any


@dataclass(frozen=True)
class TraceRow:
    trace_id: str
    session_id: str | None
    started_at: datetime
    duration_ms: int | None
    status: str


@dataclass(frozen=True)
class StepRow:
    trace_id: str
    type: str
    name: str
    provider: str | None
    latency_ms: int | None
    tokens_in: int | None
    tokens_out: int | None
    error: str | None
    created_at: datetime


@dataclass(frozen=True)
class SessionRow:
    id: str
    title: str
    username: str | None


@dataclass(frozen=True)
class Window:
    """[start, end) for the current period and the equally long period before it."""
    now: datetime
    days: int

    @property
    def start(self) -> datetime:
        return self.now - timedelta(days=self.days)

    @property
    def prev_start(self) -> datetime:
        return self.now - timedelta(days=2 * self.days)

    def current(self, t: datetime) -> bool:
        return self.start <= utc(t) <= self.now

    def previous(self, t: datetime) -> bool:
        return self.prev_start <= utc(t) < self.start

    def dates(self) -> list[date]:
        first = self.start.date() + timedelta(days=1)
        return [first + timedelta(days=i) for i in range(self.days)]


def utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile (no interpolation); None for an empty list."""
    if not values:
        return None
    s = sorted(values)
    k = max(0, math.ceil(p / 100 * len(s)) - 1)
    return float(s[k])


def delta(cur: float | None, prev: float | None) -> float | None:
    """Relative change cur vs prev (0.25 = +25%); None when there is no baseline."""
    if cur is None or not prev:
        return None
    return (cur - prev) / prev


def kpi(value: Any, prev: Any) -> dict:
    return {"value": value, "previous": prev, "delta": delta(value, prev)}
