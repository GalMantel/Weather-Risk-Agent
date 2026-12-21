# Works on Linux/macOS; on Windows use Git Bash or run the commands directly.
ifeq ($(OS),Windows_NT)
PY := backend/.venv/Scripts/python.exe
else
PY := backend/.venv/bin/python
endif

.PHONY: up down test test-frontend eval openapi

up:
	docker compose up --build

down:
	docker compose down

test:
	cd backend && ../$(PY) -m pytest -q

test-frontend:
	cd frontend && npm test

# Requires evals/run_evals.py (build order step 9 - not written yet).
eval:
	cd backend && ../$(PY) ../evals/run_evals.py

openapi:
	cd backend && ../$(PY) scripts/export_openapi.py
