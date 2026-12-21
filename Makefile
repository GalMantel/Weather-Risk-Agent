# Works on Linux/macOS; on Windows use Git Bash or run the commands directly.
ifeq ($(OS),Windows_NT)
PY := backend/.venv/Scripts/python.exe
else
PY := backend/.venv/bin/python
endif

.PHONY: up down test test-frontend eval openapi seed-demo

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

openapi:
	cd backend && ../$(PY) scripts/export_openapi.py

# ~30 days of demo usage + eval history so the admin Dashboard / FinOps / Evals pages look full.
# Remove it again with: cd backend && python scripts/seed_demo_usage.py --clear
seed-demo:
	cd backend && ../$(PY) scripts/seed_demo_usage.py
