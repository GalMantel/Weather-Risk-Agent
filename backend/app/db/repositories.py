"""Repositories. They return plain frozen dataclasses, never ORM objects."""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m

Clock = Callable[[], datetime]

MAX_PAYLOAD_BYTES = 10_000


def truncate_payload(value: Any, limit: int = MAX_PAYLOAD_BYTES) -> Any:
    """Replace oversized JSON payloads with a marker so trace rows stay small."""
    if value is None:
        return None
    raw = json.dumps(value, default=str)
    if len(raw) <= limit:
        return value
    return {"_truncated": True, "original_bytes": len(raw), "preview": raw[:limit]}


def _utc(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------- DTOs ----------
@dataclass(frozen=True)
class HubDTO:
    id: int
    slug: str
    name: str
    city: str
    state: str
    lat: float
    lon: float
    region: str
    county_fips: str
    coastal: bool


@dataclass(frozen=True)
class SessionDTO:
    id: str
    title: str
    created_at: datetime
    username: str | None = None


@dataclass(frozen=True)
class MessageDTO:
    id: int
    session_id: str
    role: str
    content: str
    structured_json: dict | None
    trace_id: str | None
    created_at: datetime


@dataclass(frozen=True)
class ScoreDTO:
    hub_id: int
    kind: str
    hazard: str
    score: float
    band: str
    components: dict
    data_coverage: dict
    data_version: str
    computed_at: datetime


@dataclass(frozen=True)
class CacheEntry:
    key: str
    source: str
    payload: Any
    fetched_at: datetime
    expires_at: datetime
    stale: bool


@dataclass(frozen=True)
class TraceStepDTO:
    seq: int
    type: str
    name: str
    provider: str | None
    input: Any
    output: Any
    latency_ms: int | None
    tokens_in: int | None
    tokens_out: int | None
    error: str | None
    created_at: datetime


@dataclass(frozen=True)
class TraceDTO:
    trace_id: str
    session_id: str | None
    started_at: datetime
    duration_ms: int | None
    status: str
    steps: list[TraceStepDTO] = field(default_factory=list)


@dataclass(frozen=True)
class AlertDTO:
    id: int
    hub_id: int
    hazard: str
    old_score: float | None
    new_score: float
    delta: float
    created_at: datetime
    delivered: bool
    delivery_info: str | None


# ---------- Repositories ----------
class HubRepo:
    def __init__(self, s: Session):
        self.s = s

    @staticmethod
    def _dto(h: m.Hub) -> HubDTO:
        return HubDTO(h.id, h.slug, h.name, h.city, h.state, h.lat, h.lon, h.region, h.county_fips, h.coastal)

    def list(self, region: str | None = None) -> list[HubDTO]:
        q = select(m.Hub).order_by(m.Hub.name)
        if region:
            q = q.where(func.lower(m.Hub.region) == region.lower())
        return [self._dto(h) for h in self.s.scalars(q)]

    def get(self, hub_id: int) -> HubDTO | None:
        h = self.s.get(m.Hub, hub_id)
        return self._dto(h) if h else None

    def get_by_slug(self, slug: str) -> HubDTO | None:
        h = self.s.scalar(select(m.Hub).where(m.Hub.slug == slug))
        return self._dto(h) if h else None


class SessionRepo:
    def __init__(self, s: Session):
        self.s = s

    @staticmethod
    def _dto(r: m.ChatSession) -> SessionDTO:
        return SessionDTO(r.id, r.title, _utc(r.created_at), r.username)

    def create(self, title: str = "", session_id: str | None = None,
               username: str | None = None) -> SessionDTO:
        row = m.ChatSession(id=session_id or str(uuid.uuid4()), title=title[:200], username=username)
        self.s.add(row)
        self.s.commit()
        return self._dto(row)

    def get(self, session_id: str) -> SessionDTO | None:
        r = self.s.get(m.ChatSession, session_id)
        return self._dto(r) if r else None

    def list(self, username: str | None = None) -> list[SessionDTO]:
        """All sessions, or only those owned by `username` (plus legacy unowned ones)."""
        q = select(m.ChatSession).order_by(m.ChatSession.created_at.desc())
        if username is not None:
            q = q.where((m.ChatSession.username == username) | (m.ChatSession.username.is_(None)))
        return [self._dto(r) for r in self.s.scalars(q)]


class MessageRepo:
    def __init__(self, s: Session):
        self.s = s

    @staticmethod
    def _dto(r: m.Message) -> MessageDTO:
        return MessageDTO(r.id, r.session_id, r.role, r.content, r.structured_json, r.trace_id, r.created_at)

    def add(self, session_id: str, role: str, content: str,
            structured_json: dict | None = None, trace_id: str | None = None) -> MessageDTO:
        row = m.Message(session_id=session_id, role=role, content=content,
                        structured_json=structured_json, trace_id=trace_id)
        self.s.add(row)
        self.s.commit()
        return self._dto(row)

    def all(self, session_id: str) -> list[MessageDTO]:
        q = select(m.Message).where(m.Message.session_id == session_id).order_by(m.Message.id)
        return [self._dto(r) for r in self.s.scalars(q)]

    def last_n(self, session_id: str, n: int) -> list[MessageDTO]:
        """Most recent n messages, returned oldest-first (ready to feed to an LLM)."""
        q = (select(m.Message).where(m.Message.session_id == session_id)
             .order_by(m.Message.id.desc()).limit(n))
        return [self._dto(r) for r in reversed(list(self.s.scalars(q)))]


class ScoreRepo:
    def __init__(self, s: Session):
        self.s = s

    @staticmethod
    def _dto(r: m.RiskScore) -> ScoreDTO:
        return ScoreDTO(r.hub_id, r.kind, r.hazard, r.score, r.band, r.components,
                        r.data_coverage, r.data_version, _utc(r.computed_at))

    def add(self, hub_id: int, kind: str, hazard: str, score: float, band: str,
            components: dict | None = None, data_coverage: dict | None = None,
            data_version: str = "", computed_at: datetime | None = None) -> ScoreDTO:
        row = m.RiskScore(hub_id=hub_id, kind=kind, hazard=hazard, score=score, band=band,
                          components=components or {}, data_coverage=data_coverage or {},
                          data_version=data_version, computed_at=computed_at or m.utcnow())
        self.s.add(row)
        self.s.commit()
        return self._dto(row)

    def latest(self, hub_id: int, kind: str, hazard: str) -> ScoreDTO | None:
        q = (select(m.RiskScore).where(m.RiskScore.hub_id == hub_id, m.RiskScore.kind == kind,
                                        m.RiskScore.hazard == hazard)
             .order_by(m.RiskScore.computed_at.desc(), m.RiskScore.id.desc()).limit(1))
        r = self.s.scalar(q)
        return self._dto(r) if r else None

    def history(self, hub_id: int, kind: str, hazard: str,
                since: datetime | None = None) -> list[ScoreDTO]:
        q = select(m.RiskScore).where(m.RiskScore.hub_id == hub_id, m.RiskScore.kind == kind,
                                      m.RiskScore.hazard == hazard)
        if since:
            q = q.where(m.RiskScore.computed_at >= since)
        q = q.order_by(m.RiskScore.computed_at, m.RiskScore.id)
        return [self._dto(r) for r in self.s.scalars(q)]

    def latest_for_all_hubs(self, kind: str, hazard: str) -> dict[int, ScoreDTO]:
        """Latest score per hub for one (kind, hazard)."""
        out: dict[int, ScoreDTO] = {}
        q = (select(m.RiskScore).where(m.RiskScore.kind == kind, m.RiskScore.hazard == hazard)
             .order_by(m.RiskScore.computed_at, m.RiskScore.id))
        for r in self.s.scalars(q):  # ascending, so later rows overwrite earlier ones
            out[r.hub_id] = self._dto(r)
        return out


def make_cache_key(source: str, params: dict) -> str:
    raw = source + "|" + json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


class CacheRepo:
    def __init__(self, s: Session, clock: Clock = m.utcnow):
        self.s = s
        self.clock = clock

    def get(self, key: str, allow_stale: bool = False) -> CacheEntry | None:
        """Fresh entry, or (if allow_stale) an expired one flagged stale=True."""
        r = self.s.get(m.ApiCache, key)
        if r is None:
            return None
        expired = _utc(r.expires_at) <= self.clock()
        if expired and not allow_stale:
            return None
        return CacheEntry(r.key, r.source, r.payload, _utc(r.fetched_at), _utc(r.expires_at), expired)

    def put(self, key: str, source: str, payload: Any, ttl_seconds: int) -> None:
        now = self.clock()
        r = self.s.get(m.ApiCache, key)
        if r is None:
            r = m.ApiCache(key=key, source=source)
            self.s.add(r)
        r.payload, r.fetched_at, r.expires_at = payload, now, now + timedelta(seconds=ttl_seconds)
        self.s.commit()


class TraceRepo:
    def __init__(self, s: Session):
        self.s = s

    def start(self, trace_id: str, session_id: str | None = None) -> None:
        if self.s.get(m.Trace, trace_id) is None:
            self.s.add(m.Trace(trace_id=trace_id, session_id=session_id))
            self.s.commit()

    def add_step(self, trace_id: str, type: str, name: str, *, provider: str | None = None,
                 input: Any = None, output: Any = None, latency_ms: int | None = None,
                 tokens_in: int | None = None, tokens_out: int | None = None,
                 error: str | None = None) -> TraceStepDTO:
        seq = (self.s.scalar(select(func.max(m.TraceStep.seq)).where(m.TraceStep.trace_id == trace_id)) or 0) + 1
        row = m.TraceStep(trace_id=trace_id, seq=seq, type=type, name=name, provider=provider,
                          input=truncate_payload(input), output=truncate_payload(output), latency_ms=latency_ms, tokens_in=tokens_in,
                          tokens_out=tokens_out, error=error)
        self.s.add(row)
        self.s.commit()
        return self._step(row)

    def finish(self, trace_id: str, duration_ms: int, status: str = "ok") -> None:
        t = self.s.get(m.Trace, trace_id)
        if t:
            t.duration_ms, t.status = duration_ms, status
            self.s.commit()

    @staticmethod
    def _step(r: m.TraceStep) -> TraceStepDTO:
        return TraceStepDTO(r.seq, r.type, r.name, r.provider, r.input, r.output, r.latency_ms,
                            r.tokens_in, r.tokens_out, r.error, _utc(r.created_at))

    def get(self, trace_id: str) -> TraceDTO | None:
        t = self.s.get(m.Trace, trace_id)
        if t is None:
            return None
        steps = self.s.scalars(select(m.TraceStep).where(m.TraceStep.trace_id == trace_id)
                               .order_by(m.TraceStep.seq))
        return TraceDTO(t.trace_id, t.session_id, _utc(t.started_at), t.duration_ms, t.status,
                        [self._step(r) for r in steps])

    def for_session(self, session_id: str) -> list[TraceDTO]:
        ids = self.s.scalars(select(m.Trace.trace_id).where(m.Trace.session_id == session_id)
                             .order_by(m.Trace.started_at))
        return [t for t in (self.get(i) for i in list(ids)) if t]


class AlertRepo:
    def __init__(self, s: Session):
        self.s = s

    @staticmethod
    def _dto(r: m.Alert) -> AlertDTO:
        return AlertDTO(r.id, r.hub_id, r.hazard, r.old_score, r.new_score, r.delta,
                        _utc(r.created_at), r.delivered, r.delivery_info)

    def add(self, hub_id: int, hazard: str, old_score: float | None, new_score: float) -> AlertDTO:
        delta = new_score - (old_score or 0.0)
        row = m.Alert(hub_id=hub_id, hazard=hazard, old_score=old_score, new_score=new_score, delta=delta)
        self.s.add(row)
        self.s.commit()
        return self._dto(row)

    def latest_for(self, hub_id: int, hazard: str) -> AlertDTO | None:
        q = (select(m.Alert).where(m.Alert.hub_id == hub_id, m.Alert.hazard == hazard)
             .order_by(m.Alert.id.desc()).limit(1))
        r = self.s.scalars(q).first()
        return self._dto(r) if r else None

    def recent(self, limit: int = 50) -> list[AlertDTO]:
        q = select(m.Alert).order_by(m.Alert.id.desc()).limit(limit)
        return [self._dto(r) for r in self.s.scalars(q)]

    def mark_delivered(self, alert_id: int, info: str, delivered: bool = True) -> None:
        r = self.s.get(m.Alert, alert_id)
        if r:
            r.delivered, r.delivery_info = delivered, info
            self.s.commit()
