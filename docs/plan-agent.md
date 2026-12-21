# Plan: Agent (LLM orchestration, tools, scoring)

## Goal and scope
Answer ranking, comparison, statistics and "why" questions with follow-up support. **Code computes; LLM chooses tools and explains.**
**Out:** free-form web browsing, numeric estimates not backed by a tool, financial modelling.

## Components / files (`backend/app/agent`, `backend/app/scoring`, `backend/app/data`)
- `agent/orchestrator.py` — loop: load history -> plan -> tool calls -> final structured answer -> persist.
- `agent/llm/base.py` — `LLMProvider` protocol; `anthropic.py`, `openai.py`, `router.py` (retry + fallback).
- `agent/schemas.py` — Pydantic models (below).
- `agent/tools.py` — typed tool registry.
- `agent/prompts.py` — system prompt with guardrails.
- `scoring/` — `hazards.py`, `normalise.py`, `config.py`, `engine.py`.
- `data/` — `open_meteo.py`, `nws.py`, `fema_nri.py`.

## LLM layer
```python
class LLMProvider(Protocol):
    name: str
    async def complete(self, messages, response_model: type[BaseModel], *, tools=None, timeout) -> LLMResult
# LLMResult: parsed model, raw text, tokens_in/out, latency_ms, provider
```
`router.py`: try primary up to N=2 times (exponential backoff) on timeout, 5xx, 429, or invalid JSON/schema (the validation error is fed back on the retry); then try fallback up to N times; if all fail, return a clean error. Every attempt logs provider, latency, tokens, error to `trace_steps`. Primary = Anthropic, fallback = OpenAI (configurable via env). Callers never see which provider answered except through the trace and `provider_used` metadata.

## Structured output (Pydantic)
```python
class AgentPlan(BaseModel):       # step 1: LLM -> code
    intent: Literal["rank","compare","stat","explain","history","out_of_scope","clarify"]
    hubs: list[str]; hazards: list[Hazard]; region: str|None
    tool_calls: list[ToolCall]    # name + validated args
class AgentResponse(BaseModel):   # step 2: final answer
    intent: str; answer: str
    ranking: list[RankedHub] = []   # hub, hazard, score, band
    evidence: list[Evidence]        # source, metric, value, period
    confidence: Literal["low","medium","high"]
    assumptions: list[str]; limitations: list[str]
    follow_ups: list[str]
```
Validation: every LLM output parsed with the model. Numbers in `ranking`/`evidence` are cross-checked against tool results; mismatches are overwritten from tool output (the code is authoritative). Tool args are validated before execution.

## Tools (signatures)
- `list_hubs(region: str|None) -> list[Hub]`
- `get_risk_score(hub: str, hazard: Hazard|"composite", kind: "exposure"|"current"="exposure") -> ScoreResult`
- `rank_hubs(hazard: Hazard|"composite", region: str|None, top_n: int=5) -> list[ScoreResult]`
- `compare_hubs(hubs: list[str], hazards: list[Hazard]) -> ComparisonResult`
- `get_climate_stats(hub: str, metric: Metric, year: int|None) -> StatResult` (e.g. `snow_day_pct`, Denver last year)
- `explain_score(hub: str, hazard: Hazard) -> ComponentBreakdown`
- `get_score_history(hub: str, hazard: Hazard, days: int) -> list[ScorePoint]`
- `get_current_risk(hub: str) -> CurrentRiskResult` (7-day forecast + live NWS alerts)
Each tool returns data + `sources` + `data_coverage`, which flows into `evidence`.

## Deterministic scoring (decided: fixed thresholds, NOT min-max)
Every component is converted to 0–100 with a **fixed linear anchor**: `score = clamp(value / full_scale, 0, 1) * 100`, where `full_scale` is a documented constant (e.g. 30 snow days/yr = 100). Scores therefore never depend on which hubs exist. FEMA NRI components use the annualized **frequency** fields (`*_AFREQ`, events per year) with fixed anchors at the ~95th national county percentile (see `docs/scoring-decisions.md`). All anchors and weights live in `scoring/config.py` (the single place to tune). Hazard score = weighted sum of its components.

Two score families:

**1. EXPOSURE (long-term, used for ranking/comparison/investment)** — 10-year Open-Meteo history + FEMA NRI.
| Hazard | Components (weight; full-scale) |
|---|---|
| winter | snow days/yr ≥1 cm (.25; 30), heavy-snow days ≥10 cm (.25; 5), days tmin < −10 °C (.15; 30), NRI winter weather (.25), NRI ice storm (.10) |
| hurricane | NRI hurricane (.70), coastal flag (.30; hub attribute) |
| flood | NRI coastal flood (.25), NRI riverine flood (.25), days precip ≥50 mm/yr (.30; 4), max 1-day precip (.20; 150 mm) |
| heat | days tmax > 35 °C (.40; 60), longest streak of days > 35 °C (.30; 30), NRI heat wave (.30) |
| severe_storm | NRI tornado (.40), NRI hail (.30), NRI strong wind (.30) |
Composite exposure = winter .25, hurricane .15, flood .25, heat .15, severe_storm .20 (configurable). Bands: <25 Low, <50 Moderate, <75 High, ≥75 Severe.

**2. CURRENT RISK (short-term, drives alerts)** — Open-Meteo 7-day forecast + NWS active alerts. Per hazard: `max(forecast_component, alert_component)`.
- forecast components (full-scale): 7-day snowfall (30 cm) -> winter; max 1-day precip (100 mm) -> flood; max tmax (43 °C) -> heat; max gust (100 km/h) -> severe_storm. Hurricane has no forecast input beyond NWS alerts (limitation).
- alert component by NWS severity: Extreme 100, Severe 70, Moderate 40, Minor 15, mapped from event name to hazard (e.g. "Winter Storm Warning" -> winter, "Flash Flood" -> flood, "Tornado/Severe Thunderstorm" -> severe_storm, "Hurricane/Tropical Storm" -> hurricane, "Excessive Heat" -> heat).
- Overall current risk = max over hazards (the worst credible hazard in the next 7 days); the top hazard is reported.

`data_coverage` lists missing/stale inputs per score. Confidence: high = all inputs fresh; medium = stale cache or proxy used; low = ≥1 component missing. The scorer is pure functions over plain dicts, unit-tested with fixtures.

## Prompt guardrails
Never invent numbers; only quote tool results; refuse hubs not in the list and non-US/long-range forecast questions (`out_of_scope`); always fill assumptions + limitations; ask to clarify ambiguous regions; resolve follow-ups ("and Chicago?") from session history.

## Implementation tasks
1. Data clients + cache (with recorded fixtures).
2. Scoring engine + config + unit tests.
3. Schemas.
4. Provider interface, Anthropic and OpenAI providers, router (retry/fallback).
5. Tools + registry with arg validation.
6. Orchestrator (plan -> execute -> answer), history loading, trace recording.
7. Cross-check/override of numbers from tool output.
8. Prompt tuning against eval set.

## Testing
Scoring golden tests; fake providers for retry/fallback/invalid-JSON paths; tool tests with fixtures; orchestrator tests with scripted fake LLM; eval set (see overview) for end-to-end.

## Risks and open questions
- Fixed anchors are judgement calls; document each in the design doc and make them easy to tune.
- Open-Meteo has no ice/freezing-rain field -> proxy (tmin ≤ 0 with precip), flagged as a limitation.
- FEMA is county-level; hub county mapping must be correct.
- LLM nondeterminism: temperature 0, assert on tool calls/data in evals.
- Provider keys: if only one of ANTHROPIC_API_KEY/OPENAI_API_KEY is set, run without fallback and log a warning (never crash).
