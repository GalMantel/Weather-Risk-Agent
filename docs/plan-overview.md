# Plan: Overview — Weather Risk Intelligence Agent

## Goal and scope
Help logistics analysts decide which of ~12 fixed US hubs are most exposed to weather disruption. A chat agent answers ranking, comparison, statistic and explanation questions. **Code computes all scores; the LLM selects tools and explains results.**

**In:** 12 fixed hubs, 5 hazards (winter, hurricane, flood, heat, severe_storm), deterministic scoring, chat UI + REST API (plain JSON), conversation + score history, primary/fallback LLM, structured (Pydantic) output, traces, eval set, daily score-change alerts, optional voice.
**Out:** facility-level modelling, financial-loss estimates, non-US hubs, user auth, multi-tenant, forecasts beyond 7 days, climate-change projections.

## Architecture
```
React/Vite/TS --HTTP/JSON--> FastAPI --> agent/ --> LLM (primary -> fallback)
                                 |          |--> tools --> scoring/ (pure functions)
                                 |          |--> data/ clients (Open-Meteo, NWS, FEMA NRI) -> api_cache
                                 +--> SQLAlchemy --> Postgres (SQLite for dev/tests)
APScheduler (in backend) --> recompute scores --> risk_scores + alerts (+ optional webhook)
```
How parts talk:
- Frontend -> Backend: JSON over HTTP; `POST /api/chat` returns the answer plus trace steps in one JSON response (no streaming).
- Backend -> Agent: in-process call `run_agent(session_id, message, trace_ctx)`.
- Agent -> LLM: via a single `LLMProvider` interface; provider switching is invisible to callers.
- Agent -> Scoring/Data: typed tools; tools read cached data through `data/` and call pure scoring functions.
- Everything persists through SQLAlchemy repositories in `db/`.

## Repository structure
```
frontend/                 React + Vite + TS
backend/
  app/
    api/                  routers, schemas, middleware
    agent/                orchestrator, prompts, tools, llm/ (providers), schemas
    scoring/              formulas, config (weights, thresholds), normalisation
    data/                 open_meteo.py, nws.py, fema_nri.py, cache.py
    db/                   models, session, repositories, seed, alembic/
    observability/        logging, trace context, trace recorder
    jobs/                 scheduler, recompute_scores, alerting
    config.py             pydantic-settings
  tests/
evals/                    cases.yaml, run_evals.py
docs/                     plans, design.md, session log
docker-compose.yml  .env.example  Makefile  README.md
```

## Data storage choice (summary)
PostgreSQL through SQLAlchemy 2 + Alembic; SQLite for local dev/tests. Details in `plan-database.md`.

## Public data sources
Open-Meteo Archive + Forecast (no key), NWS alerts API (User-Agent required), FEMA National Risk Index (county ratings, preloaded snapshot). Details in `plan-database.md` (cache) and `plan-agent.md` (use in scoring).

## Cross-cutting assumptions
- Hubs are points (lat/lon), not facilities. Baseline = last 10 full calendar years.
- Scores are 0–100 from **fixed documented thresholds** (independent of the hub set), not probabilities. Two families: long-term EXPOSURE (history + FEMA NRI; ranking) and short-term CURRENT RISK (7-day forecast + NWS; alerts).
- FEMA NRI is county-level and used as a proxy for hurricane/flood.
- Open-Meteo free tier is non-commercial; commercial use needs a paid plan.
- Every answer states confidence, assumptions and limitations.

## Build order
1. Repo skeleton, config, docker-compose, `.env.example`
2. DB models, migrations, hub seed
3. Data clients + cache
4. Scoring module + unit tests (no LLM needed)
5. LLM layer (interface, providers, retry/fallback, schema validation)
6. Agent tools + orchestrator + traces
7. FastAPI endpoints (chat, history, traces)
8. Frontend chat + reasoning panel
9. Eval set + `make eval`
10. Scheduler + alerts
11. Observability polish, design doc, README, AI session log
12. Voice (optional, last)

## Run
`docker compose up` (postgres, backend, frontend). `make eval` runs the evaluation. `make test` runs pytest.

## Risks and open questions
Per-part risks are in each plan.

## Decisions (confirmed by user)
1. Anthropic primary + OpenAI fallback; keys from `.env`; one key missing -> run without fallback and log a warning.
2. 12 hubs as listed; Midwest = Chicago, Minneapolis, Detroit, Kansas City.
3. Fixed-threshold scoring; EXPOSURE vs CURRENT RISK split; 5-point alert threshold on CURRENT RISK; `severe_storm` hazard from NRI.
4. FEMA NRI: bundled snapshot CSV filtered to the hubs' counties, source URL + date documented.
5. Plain JSON responses including trace steps.
6. In-process APScheduler + `POST /api/webhooks/recompute`.
7. Voice: Web Speech API only, hidden when unsupported, built last.
8. Local docker-compose first; Render + Neon Postgres if time allows.

Process: stop after each part (DB, scoring + data, agent, API, frontend) to show results and run tests.
