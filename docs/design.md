# Design: Weather Risk Intelligence Agent

Chat agent that helps logistics analysts decide which of 12 fixed US hubs are most exposed to weather disruption. **Code computes every score; the LLM only chooses tools and explains the results.**

## 1. System architecture

```
 React/Vite/TS  --HTTP/JSON (bearer token)-->  FastAPI
 (chat, risk map, admin)                         |
                                                 |-- /api/chat --> agent/orchestrator.py
                                                 |                   |-- LLM router: Claude -> Haiku -> OpenAI
                                                 |                   |     (Pydantic schemas: AgentPlan, AgentResponse)
                                                 |                   '-- tools (agent/tools.py, parallel)
                                                 |                         |-- scoring/  (pure functions, fixed anchors)
                                                 |                         '-- data/     Open-Meteo, NWS, FEMA NRI snapshot
                                                 |                                       '-> api_cache (read-through, stale fallback)
                                                 |-- /api/sessions, /hubs, /alerts, /traces, /admin/*
                                                 '-- /api/webhooks/recompute  (X-Webhook-Secret)
 APScheduler (in backend, daily) --> jobs/recompute --> risk_scores --> jobs/alerting --> alerts (+ outbound webhook)
 SQLAlchemy repositories --> PostgreSQL (SQLite for dev/tests)
```

**How the parts talk**
- **Frontend -> API:** JSON over HTTP; one `POST /api/chat` returns the structured answer plus trace id. The UI never talks to an LLM or data source.
- **API -> agent:** in-process call `run_agent(session_id, message, ctx, llm)`.
- **Agent turn (two LLM calls):** (1) *plan*: LLM returns an `AgentPlan` (intent + tool calls); (2) tools run concurrently and return typed `ToolResult`s (scores, evidence, `data_coverage`); (3) *answer*: LLM returns an `AgentResponse` using only those results.
- **Guardrail (`reconcile`):** after step 3, ranking numbers are overwritten from tool output, rows no tool produced are dropped, evidence is replaced by tool evidence, and confidence is capped by data coverage (missing -> low, stale/proxy -> medium).
- **Follow-ups:** last 10 messages are replayed; the last 2 assistant turns also carry a compact record of their tool results.
- **Alerts:** the scheduler (or the webhook endpoint) recomputes current-risk scores, compares with the previous stored score, and creates an alert when the change is at least `ALERT_THRESHOLD` or the band changes; optional delivery to `ALERT_WEBHOOK_URL` with one retry.
- **Resilience:** each LLM provider gets retries with backoff; invalid structured output is fed back to the model; if all fail the API returns a clean error answer.

## 2. Scoring logic (deterministic KPI)
Two families of 0-100 indices, per hazard (winter, hurricane, flood, heat, severe_storm) and a weighted composite:
- **Exposure** (long-term, used to rank/invest): last 10 full years of Open-Meteo daily history (snow days, hot days, heavy-rain days, gust days, ...) plus FEMA NRI *annualized event frequencies* for the hub's county.
- **Current** (next 7 days): Open-Meteo forecast plus live NWS alerts. Used for alerts and "right now" questions.
- Every component is `clamp(value / full_scale) * 100` with fixed anchors in `scoring/config.py`, so adding a hub never changes another hub's score. Rationale and known limits: `docs/scoring-decisions.md`.

## 3. Structured output
LLM <-> code traffic is typed with Pydantic models in `agent/schemas.py` (`AgentPlan`, `AgentResponse`, per-tool `*Args`). Responses are validated; tool arguments are validated again before execution; failures become `ok=false` tool results rather than exceptions.

## 4. Data storage choice
**PostgreSQL via SQLAlchemy 2 + Alembic; SQLite for local dev and tests.** Concurrent writers (API requests plus the scheduler) and JSON columns for raw payloads, traces and score components fit Postgres; generic SQLAlchemy `JSON` keeps models portable so tests run on in-memory SQLite. A document or vector DB was rejected: history queries are relational and there is no retrieval need.

| Table | Purpose |
|---|---|
| `hubs` | 12 seeded hubs (lat/lon, region, county FIPS) |
| `sessions`, `messages` | conversations; assistant rows keep the structured JSON and tool context |
| `risk_scores` | score history per hub/kind/hazard with components, coverage and `data_version` |
| `api_cache` | read-through cache of external calls (archive 30 d, forecast 1 h, NWS 10 min); stale served on failure and flagged |
| `traces`, `trace_steps` | every LLM attempt and tool call: latency, tokens, errors (powers Dashboard and FinOps) |
| `alerts` | score-change alerts and webhook delivery status |
| `eval_runs`, `eval_results` | eval history shown on the Evals admin page |

FEMA NRI is a bundled CSV snapshot (`backend/app/data/fema_nri_snapshot.csv`, source in `FEMA_NRI_SOURCE.md`), so there is no runtime dependency on it.

## 5. Repository structure
```
backend/app/
  api/            routers (chat, sessions, hubs, alerts, auth, admin, traces, health), schemas
  agent/          orchestrator, prompts, tools, schemas, llm/ (anthropic, openai, router)
  scoring/        config (anchors, weights), hazards, engine, normalise, service
  data/           open_meteo, nws, fema_nri, cache, http
  db/             models, repositories, session, seed
  jobs/           scheduler, recompute, alerting
  evals/          cases.yaml, grading, runner
  analytics/      usage, FinOps, pricing
  observability/  logging, trace middleware, recorder
backend/alembic/  migrations      backend/tests/  pytest suite
frontend/src/     pages, components (chat, map, charts), hooks, auth, api client
evals/run_evals.py   docs/   docker-compose.yml   Makefile   .env.example
```

## 6. Evaluation
`backend/app/evals/cases.yaml` holds golden questions graded by deterministic checks on the structured response and the trace (intent, tools used, ranking contents, mentions, limitations present, latency). Run with `make eval` or from Admin -> Evals; results are stored per run.

## 7. Assumptions, uncertainty and scope
- Hubs are points (lat/lon), not facilities; baseline is the last 10 full calendar years.
- Scores are fixed-threshold indices, **not probabilities** and not financial loss.
- FEMA NRI frequencies are county-wide, so large counties are inflated and tiny ones understated.
- ERA5 reanalysis smooths wind gusts; true peaks are higher.
- "Snow day" means at least 1 cm of snowfall; "last year" means the previous calendar year.
- Open-Meteo's free tier is non-commercial.
- Every answer carries confidence, assumptions and limitations; out-of-scope questions (other locations, non-US, beyond 7 days, loss modelling) are refused.
- Auth is a demo layer (two fixed accounts, signed tokens), not an identity provider.

**Future work:** streaming responses, sub-county precision, durable multi-instance scheduler.
