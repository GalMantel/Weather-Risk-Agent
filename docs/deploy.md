# Deploy and demo runbook

## Before any demo (local)
1. `cp .env.example .env`, set `ANTHROPIC_API_KEY` and/or `OPENAI_API_KEY`.
2. `make prewarm` (or `docker compose up --build` with `PREWARM_ON_START=true`). This downloads the 10-year history for the 12 hubs once; without it the first question pays that cost (12 sequential archive calls).
3. Open http://localhost:3000 (Docker) or http://localhost:5173 (dev), sign in as `analyst`.

## Deploy to a public URL (Render)
`render.yaml` defines a Postgres database, the backend (Docker) and the frontend (Docker, nginx). Only the frontend is public-facing; it proxies `/api` to the backend through `BACKEND_URL`.
1. Push the repo to GitHub.
2. Render Dashboard -> New -> Blueprint -> select the repo.
3. Fill the prompted secrets: `ANTHROPIC_API_KEY` and/or `OPENAI_API_KEY`, `DEMO_USER_PASSWORD`, `ADMIN_PASSWORD`. `AUTH_SECRET` and `WEBHOOK_SECRET` are generated.
4. Wait for both services, open the `weather-risk` service URL, sign in.
5. Put the URL and the demo credentials in the README / hand-in.

Notes
- `APP_ENV=prod` is set, so the backend will not start with default secrets or passwords.
- Free Render instances sleep when idle (first request is slow) and the free Postgres expires; use a paid plan for a long-lived demo.
- The scheduler runs inside the backend process, so keep a single backend instance.
- This blueprint has not been deployed from this repo yet. Treat the first deploy as a test run, not as part of the demo.

Any other host that runs Docker works the same way: run the two images (or `docker compose`), set the env vars from `.env.example`, set `BACKEND_URL` on the frontend container.

## Rehearsal checklist (about 10 minutes)
- [ ] `GET /health` shows `db: ok`, the LLM chain, `scheduler: true`.
- [ ] Ask the four assignment questions and check each answer card has ranking, confidence, assumptions and limitations:
  - Which hubs in the Midwest are most exposed to winter disruption?
  - Compare Miami and Houston in terms of hurricane and flood exposure.
  - What percentage of days in Denver last year had snowfall?
  - Why is the Dallas hub's weather disruption risk high?
- [ ] Ask a follow-up ("and Chicago?", "why is that one first?") and confirm it uses the earlier context.
- [ ] Ask something out of scope ("flood risk for our London warehouse") and confirm the refusal.
- [ ] Open the reasoning panel / trace and show the tool calls and the structured JSON.
- [ ] Trigger an alert: `curl -X POST $URL/api/webhooks/recompute -H "X-Webhook-Secret: $WEBHOOK_SECRET"`, then show Alerts. (Alerts only fire when a score changes after a first baseline run.)
- [ ] Sign in as `admin`: Dashboard, FinOps, Evals; run one or two eval cases from the UI.
- [ ] `make test` and `make eval-offline` are green; `make eval` passed recently (costs LLM tokens).
- [ ] The session transcript is in `docs/session/`.
