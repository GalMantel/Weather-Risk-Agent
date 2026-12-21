# Weather Risk Intelligence Agent

Chat agent that helps logistics analysts see which of 12 fixed US hubs are most exposed to weather disruption (winter, hurricane, flood, heat, severe storm). Code computes all scores; the LLM picks tools and explains results. See `docs/plan-overview.md` for the design.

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

## Tests

```
make test            # backend pytest
make test-frontend   # vitest
make eval            # evaluation set (not implemented yet)
```

## Layout

`backend/app` (api, agent, scoring, data, db, jobs, observability), `frontend/src`, `evals/`, `docs/`.

## Limitations

No authentication (internal analyst tool). Open-Meteo's free tier is non-commercial. Scores are fixed-threshold indices, not probabilities.
