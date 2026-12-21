# Plan: Database

## Goal and scope
Persist hubs, conversation history, risk-score history, external-API cache, agent traces and alerts.
**Out:** analytics warehouse, multi-tenant schemas, user accounts.

## Choice and justification
**PostgreSQL via SQLAlchemy 2.0 + Alembic**, with SQLite for local dev and tests.
- Writers are concurrent (API requests + scheduler job) -> Postgres handles this; SQLite serialises writes.
- JSONB suits raw API payloads, trace inputs/outputs and score components.
- Score history is time-series-like; indexed `(hub_id, hazard, computed_at)` queries are simple and fast.
- Managed Postgres is available on every deploy target.
- SQLAlchemy keeps models portable: use generic `JSON` type (JSONB variant on Postgres), no Postgres-only SQL, so tests run on in-memory SQLite.
Rejected: SQLite only (concurrency, deploy), document DB (relational history queries are natural), vector DB (no retrieval need).

## Tables
| Table | Key columns |
|---|---|
| `hubs` | id, slug, name, city, state, lat, lon, region, county_fips, coastal (bool) |
| `sessions` | id (uuid), created_at, title |
| `messages` | id, session_id FK, role (user/assistant), content, structured_json, trace_id, created_at |
| `risk_scores` | id, hub_id FK, kind (`exposure`/`current`), hazard (incl. `composite`), score, band, components JSON, data_coverage JSON, data_version, computed_at |
| `api_cache` | key (pk, hash of source+params), source, payload JSON, fetched_at, expires_at |
| `traces` | trace_id (pk), session_id, started_at, duration_ms, status |
| `trace_steps` | id, trace_id FK, seq, type (llm/tool/data/error), name, provider, input JSON, output JSON, latency_ms, tokens_in, tokens_out, error, created_at |
| `alerts` | id, hub_id, hazard, old_score, new_score, delta, created_at, delivered (bool), delivery_info |
Indexes: `messages(session_id, created_at)`, `risk_scores(hub_id, kind, hazard, computed_at)`, `trace_steps(trace_id, seq)`, `api_cache(expires_at)`.

## Seed data (12 hubs)
Seattle WA, Denver CO, Dallas TX, Houston TX, Miami FL, Atlanta GA, Chicago IL, Minneapolis MN, Detroit MI, Kansas City MO, New York NY, Phoenix AZ. Region tags: West, Mountain, South, Southeast, Midwest, Northeast. Midwest = Chicago, Minneapolis, Detroit, Kansas City. Seed lives in `db/seed.py`, idempotent.

## Cache strategy
Read-through in `data/cache.py`: key = sha256(source + sorted params). TTLs: historical archive 30 days (immutable past data, refresh yearly), forecast 1 hour, NWS alerts 10 min, FEMA NRI from the bundled snapshot (no network). Cache miss -> fetch -> store. On fetch failure, serve stale entry and flag `stale=true` into `data_coverage`. Historical per-hub pulls are done once per hub (12 calls per 10 years), far under rate limits.

## Components / files
`db/models.py`, `db/session.py`, `db/repositories/{hubs,sessions,scores,cache,traces,alerts}.py`, `db/seed.py`, `db/alembic/`, `data/fema_nri_snapshot.csv`, `data/FEMA_NRI_SOURCE.md`.

## Interfaces
Repositories return plain Pydantic/dataclass objects, never ORM objects, to other modules. Example: `ScoreRepo.latest(hub_id, hazard)`, `ScoreRepo.history(hub_id, hazard, since)`, `MessageRepo.last_n(session_id, n)`, `CacheRepo.get/put`.

## Implementation tasks
1. Models + Alembic initial migration (works on Postgres and SQLite).
2. Session factory driven by `DATABASE_URL`.
3. Repositories.
4. Seed hubs + FEMA snapshot loader.
5. Cache repo with TTL + stale read.
6. Trace/step writers (used by observability).

## Testing
Repository tests on in-memory SQLite; one CI/compose smoke run against Postgres; migration up/down test; cache TTL tests with injectable clock.

## Risks and open questions
- JSON type differences between SQLite and Postgres (mitigate with SQLAlchemy `JSON` + variant).
- Trace payload size growth -> truncate large outputs (e.g. 10 KB) and add retention later.
- FEMA snapshot decided: bundled CSV filtered to the 12 hubs' counties, committed at `backend/app/data/fema_nri_snapshot.csv` with `FEMA_NRI_SOURCE.md` documenting source URL + download date. Risk: county FIPS must be correct; verify when building the file.
