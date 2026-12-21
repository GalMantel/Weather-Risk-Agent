"""Request/response models: single source of truth for the OpenAPI contract."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.agent.schemas import AgentResponse, HazardOrComposite


class ChatRequest(BaseModel):
    session_id: UUID | None = None
    message: str = Field(min_length=1, max_length=4000)


class TraceStepOut(BaseModel):
    seq: int
    type: str
    name: str
    provider: str | None = None
    input: Any = None
    output: Any = None
    latency_ms: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    error: str | None = None
    created_at: datetime


class ChatResponse(BaseModel):
    session_id: str
    trace_id: str
    response: AgentResponse
    steps: list[TraceStepOut]
    provider_used: str | None = None


class SessionOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    username: str | None = None


class MessageOut(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    structured_json: dict | None = None
    trace_id: str | None = None
    created_at: datetime


class ScoreOut(BaseModel):
    kind: str
    hazard: str
    score: float
    band: str
    components: dict = {}
    data_coverage: dict = {}
    computed_at: datetime


class HubOut(BaseModel):
    id: int
    slug: str
    name: str
    city: str
    state: str
    lat: float
    lon: float
    region: str
    coastal: bool
    exposure: ScoreOut | None = None  # latest composite exposure
    current: ScoreOut | None = None   # latest composite current risk


class TraceOut(BaseModel):
    trace_id: str
    session_id: str | None
    started_at: datetime
    duration_ms: int | None
    status: str
    steps: list[TraceStepOut]


class AlertOut(BaseModel):
    id: int
    hub_id: int
    hub_slug: str | None = None
    hub_name: str | None = None
    hazard: str
    old_score: float | None
    new_score: float
    delta: float
    created_at: datetime
    delivered: bool
    delivery_info: str | None = None


class RecomputeOut(BaseModel):
    status: Literal["completed", "already_running"]
    trace_id: str | None = None
    hubs: int = 0
    alerts: int = 0
    delivered: int = 0
    suppressed: int = 0
    skipped: list[str] = []


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    db: Literal["ok", "error"]
    llm: str  # e.g. "anthropic+openai", "anthropic (no fallback)", "unavailable"
    scheduler: bool


class ErrorBody(BaseModel):
    code: str
    message: str
    trace_id: str | None = None


class ErrorOut(BaseModel):
    error: ErrorBody


ScoreHazard = HazardOrComposite
