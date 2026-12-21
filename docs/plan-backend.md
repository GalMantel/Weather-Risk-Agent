# Plan: Backend (FastAPI API)

## Goal and scope
Expose the agent over REST (plain JSON), persist history, provide traces and alerts, run the scheduled recompute job, handle config/secrets and observability.
**Out:** authentication/authorization (assume internal analyst tool; note as limitation), rate limiting beyond basic, multi-instance scheduling.

## Components / files (`backend/app`)
`main.py` (app factory, lifespan starts scheduler), `config.py` (pydantic-settings), `api/{chat,sessions,hubs,traces,alerts,health}.py`, `api/schemas.py`, `observability/{logging,context,recorder}.py`, `jobs/{scheduler,recompute,alerting}.py`, `Dockerfile`, `pyproject.toml`.

## API contract
| Method / path | Purpose |
|---|---|
| `POST /api/chat` body `{session_id?: uuid, message: str}` | Runs the agent; returns plain JSON `{session_id, trace_id, response: AgentResponse, steps: TraceStep[], provider_used}` |
| `GET /api/sessions` | List sessions |
| `GET /api/sessions/{id}/messages` | Message history incl. `structured_json` |
| `GET /api/hubs` | Hubs + latest composite score |
| `GET /api/hubs/{id}/scores?hazard=&days=` | Score history |
| `GET /api/traces/{trace_id}` | Ordered steps (tool calls, inputs/outputs, provider, latency, tokens, errors) |
| `GET /api/sessions/{id}/traces` | Traces for a conversation |
| `GET /api/alerts` | Recent score-change alerts |
| `POST /api/webhooks/recompute` (shared-secret header) | Trigger recompute on demand |
| `GET /health` | Liveness + DB + provider config check |

**Decided: plain JSON, no streaming.** The response includes the trace `steps` so the UI can render the reasoning panel without a second call (`/api/traces/{id}` remains for past messages). Pydantic request/response models are the single source of truth; export OpenAPI for the frontend types.

## Observability
- Middleware generates `trace_id` (uuid4) per request, sets `X-Trace-Id`, binds to structlog context.
- JSON logs via structlog: timestamp, level, trace_id, session_id, event, plus per-step fields.
- `recorder.py` writes each agent step to `trace_steps`: tool call inputs/outputs (truncated), LLM provider, latency, tokens, errors, data sources.
- Logs never contain API keys; message content is logged at debug level only.

## Scheduled alert job
APScheduler (in-process) daily at 06:00 UTC (configurable): refresh forecast/NWS data, recompute all scores, insert `risk_scores`, compare with previous; if the **current-risk** score changes by ≥ `ALERT_THRESHOLD` (default 5 points) or its band changes (exposure scores are long-term and recomputed only when data refreshes), insert `alerts` and optionally POST to `ALERT_WEBHOOK_URL` (retry once, record delivery status). Scores use fixed anchors so they are independent of other hubs. Recompute is idempotent and also reachable via the webhook endpoint.

## Config (`.env.example`)
`DATABASE_URL`, `LLM_PRIMARY` / `LLM_FALLBACK`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, model names, `LLM_TIMEOUT_S`, `LLM_MAX_RETRIES`, `NWS_USER_AGENT`, `ALERT_THRESHOLD`, `ALERT_WEBHOOK_URL`, `WEBHOOK_SECRET`, `CORS_ORIGINS`, `LOG_LEVEL`. No secrets in code or compose files; compose reads `.env`.

## Implementation tasks
1. Project skeleton, config, Dockerfile, compose with Postgres + healthcheck.
2. Logging + trace middleware.
3. Hubs/sessions/messages endpoints on top of repositories.
4. `/api/chat` wired to `run_agent`, returning response + steps.
5. Traces endpoints.
6. Scheduler, recompute job, alerts + webhook.
7. Error handling (uniform error JSON, provider-down -> 503 with message).
8. OpenAPI export for frontend types.

## Testing
FastAPI TestClient + SQLite; fake agent for response-shape tests; scheduler job test with fake scores to verify threshold logic; middleware test that `X-Trace-Id` appears in response, logs and trace rows.

## Risks and open questions
- In-process scheduler runs twice if scaled to multiple instances (acceptable at one instance; document).
- Long agent runs vs HTTP timeouts -> cap tool calls (e.g. max 6) and overall deadline.
- Missing LLM key: start with a logged warning; if neither key is set, /health reports `llm: unavailable` and chat returns 503.
