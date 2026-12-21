FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY pyproject.toml ./
COPY app ./app
RUN pip install -e .
COPY alembic.ini ./
COPY alembic ./alembic
EXPOSE 8000
# Migrate (Postgres), then serve. Hubs are seeded on startup.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
