# Weather Risk Intelligence Agent

Chat agent that helps logistics analysts see which of 12 fixed US hubs are most exposed to weather disruption (winter, hurricane, flood, heat, severe storm). Code computes all scores; the LLM picks tools and explains results. See `docs/plan-overview.md` for the design.

## Deliverables

- [x] Source code and run instructions (this file)
- [x] Design/architecture document: [docs/design.md](docs/design.md)
- [x] Deploy and demo runbook: [docs/deploy.md](docs/deploy.md) (`render.yaml` blueprint, `make prewarm`)
- [ ] Full AI session log: export into [docs/session/](docs/session/README.md)

## Quick start (Docker)

```
cp .env.example .env        # then set ANTHROPIC_API_KEY and/or OPENAI_API_KEY
docker compose up --build
```

- Frontend: http://localhost:3000
- API: http://localhost:8000 (health: `/health`, docs: `/docs`)

With only one LLM key set the app runs without fallback and logs a warning. With neither, `/health` reports `llm: unavailable` and chat returns 503.

## Local dev (no Docker)

Backend (SQLite by default):
```
cd backend
python -m venv .venv
.venv/Scripts/activate            # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Frontend:
```
cd frontend
npm install
npm run dev                       # http://localhost:5173, proxies /api to the backend
```
The dev proxy targets `http://localhost:8000`; set `API_TARGET` to point it elsewhere.

## Sign in

The accounts below are **local-demo defaults only**. For any shared or deployed instance set `APP_ENV=prod` and change `AUTH_SECRET`, `WEBHOOK_SECRET`, `DEMO_USER_PASSWORD` and `ADMIN_PASSWORD`: the backend refuses to start in `prod` while any of them is still a default.

| Account | Password | Access |
|---|---|---|
| `analyst` | `analyst123` | Risk Assistant (chat), Risk Map |
| `admin` | `admin123` | everything above + Admin: Dashboard, FinOps, Evals |

Accounts and passwords come from `DEMO_USER*` / `ADMIN_*` in `.env`; tokens are HMAC-signed with `AUTH_SECRET` (change it). Analysts see only their own conversations; admins see all.

## Alerts

A daily job (and `POST /api/webhooks/recompute` with header `X-Webhook-Secret`) recomputes the 7-day risk of every hub. An alert is created when a score moves by `ALERT_THRESHOLD` or changes band, at most once per `ALERT_COOLDOWN_H` hours per hub and hazard. If `ALERT_WEBHOOK_URL` is set it receives a JSON POST signed in `X-Signature` (`sha256=` + HMAC-SHA256 of the raw body, keyed with `WEBHOOK_SECRET`). `POST /api/chat` is limited to `CHAT_RATE_LIMIT_PER_MIN` questions per user (HTTP 429).

## Admin pages

- **Dashboard**: queries, active users, success rate, p50/p95 latency, tool usage, network risk bands, alerts, system health.
- **FinOps**: estimated LLM spend from recorded token usage x list prices (`backend/app/analytics/pricing.py`, override with `MODEL_PRICING_JSON`), spend by model and stage, fallback rate, most expensive conversations.
- **Evals**: run the golden question set (`backend/app/evals/cases.yaml`) against the live agent from the UI, watch progress, and drill into each case's checks. Each run calls the real LLM (about $0.40 per full run on Sonnet 5.5).

Demo history so the charts aren't empty (fake users `j.rivera`, `m.chen`, `s.patel`; ~45 days of queries, scores, alerts, eval runs):
```
make seed-demo                                        # or: cd backend && python scripts/seed_demo_usage.py
cd backend && python scripts/seed_demo_usage.py --clear   # remove only the seeded rows
```

## Tests

```
make test            # backend pytest
make test-frontend   # vitest
make eval            # golden-question eval against the live agent (costs LLM tokens)
```

## Layout

`backend/app` (api, agent, scoring, data, db, jobs, observability), `frontend/src`, `evals/`, `docs/`.

## Limitations

Auth is a light demo layer (fixed accounts from `.env`, no user management). FinOps figures are estimates from list prices, not invoices. Open-Meteo's free tier is non-commercial. Scores are fixed-threshold indices, not probabilities.
