# Works on Linux/macOS; on Windows use Git Bash or run the commands directly.
ifeq ($(OS),Windows_NT)
PY := backend/.venv/Scripts/python.exe
else
PY := backend/.venv/bin/python
endif

.PHONY: up down test test-frontend eval eval-offline prewarm openapi seed-demo

up:
	docker compose up --build

down:
	docker compose down

test:
	cd backend && ../$(PY) -m pytest -q

test-frontend:
	cd frontend && npm test

# Runs the eval set against the real LLM (costs money). Results also appear in Admin -> Evals.
eval:
	cd backend && ../$(PY) ../evals/run_evals.py

# No LLM, no network, no cost: golden scoring orderings + schema/router/grader/eval-case tests.
eval-offline:
	cd backend && ../$(PY) -m pytest -q tests/test_scoring_golden.py tests/test_scoring.py tests/test_router.py tests/test_evals.py

# Download + cache the 10-year history for all 12 hubs (about a minute) so the first question is fast.
prewarm:
	cd backend && ../$(PY) scripts/prewarm.py

openapi:
	cd backend && ../$(PY) scripts/export_openapi.py

# ~30 days of demo usage + eval history so the admin Dashboard / FinOps / Evals pages look full.
# Remove it again with: cd backend && python scripts/seed_demo_usage.py --clear
seed-demo:
	cd backend && ../$(PY) scripts/seed_demo_usage.py
