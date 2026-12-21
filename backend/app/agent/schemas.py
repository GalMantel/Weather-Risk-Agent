"""Pydantic models for agent I/O, tool args and tool results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Hazard = Literal["winter", "hurricane", "flood", "heat", "severe_storm"]
HazardOrComposite = Literal["winter", "hurricane", "flood", "heat", "severe_storm", "composite"]
Metric = Literal["snow_day_pct", "snow_days", "heavy_snow_days", "hot_days", "heavy_rain_days",
                 "cold_days", "max_1day_precip_mm", "avg_tmax_c", "total_precip_mm"]
Intent = Literal["rank", "compare", "stat", "explain", "history", "out_of_scope", "clarify"]


class ToolCall(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class AgentPlan(BaseModel):
    intent: Intent
    hubs: list[str] = []
    hazards: list[Hazard] = []
    region: str | None = None
    tool_calls: list[ToolCall] = []


class RankedHub(BaseModel):
    hub: str
    hazard: str
    score: float
    band: str


class Evidence(BaseModel):
    source: str
    metric: str
    value: str
    period: str = ""


class AgentResponse(BaseModel):
    intent: str
    answer: str
    ranking: list[RankedHub] = []
    evidence: list[Evidence] = []
    confidence: Literal["low", "medium", "high"] = "medium"
    assumptions: list[str] = []
    limitations: list[str] = []
    follow_ups: list[str] = []


# ---- tool args ----
class ListHubsArgs(BaseModel):
    region: str | None = None


class GetRiskScoreArgs(BaseModel):
    hub: str
    hazard: HazardOrComposite = "composite"
    kind: Literal["exposure", "current"] = "exposure"


class RankHubsArgs(BaseModel):
    hazard: HazardOrComposite = "composite"
    region: str | None = None
    top_n: int = Field(5, ge=1, le=12)
    kind: Literal["exposure", "current"] = "exposure"


class CompareHubsArgs(BaseModel):
    hubs: list[str] = Field(min_length=2)
    hazards: list[Hazard] = Field(default_factory=list)


class GetClimateStatsArgs(BaseModel):
    hub: str
    metric: Metric
    year: int | None = None


class ExplainScoreArgs(BaseModel):
    hub: str
    hazard: HazardOrComposite = "composite"


class GetScoreHistoryArgs(BaseModel):
    hub: str
    hazard: HazardOrComposite = "composite"
    days: int = Field(30, ge=1, le=365)


class GetCurrentRiskArgs(BaseModel):
    hub: str


class ScoreResult(BaseModel):
    hub: str
    hazard: str
    kind: str
    score: float
    band: str
    components: dict = {}
    confidence: Literal["low", "medium", "high"] = "high"


class ToolResult(BaseModel):
    tool: str
    ok: bool = True
    error: str | None = None
    data: Any = None
    sources: list[str] = []
    data_coverage: dict = {}
    evidence: list[Evidence] = []
    scores: list[ScoreResult] = []  # authoritative numbers for cross-checking
