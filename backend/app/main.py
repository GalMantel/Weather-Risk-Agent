"""App factory. Lifespan wires DB, HTTP client, LLM router and the scheduler."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.llm.router import build_router
from app.agent.orchestrator import run_agent
from app.api import admin, alerts, auth, chat, health, hubs, sessions, traces
from app.api.errors import install_error_handlers
from app.config import Settings, get_settings
from app.db.models import Base
from app.db.seed import seed_hubs
from app.evals.runner import mark_interrupted
from app.db.session import ensure_sqlite_columns, make_engine, make_session_factory
from app.jobs.scheduler import start_scheduler
from app.observability.logging import configure_logging, get_logger
from app.observability.middleware import TraceMiddleware


def create_app(settings: Settings | None = None, *, engine=None, llm="auto", run_agent_fn=None,
               scheduler: bool | None = None) -> FastAPI:
    """Overrides (engine, llm, run_agent_fn, scheduler) exist for tests."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    log = get_logger("main")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        eng = engine or make_engine(settings.database_url)
        if str(eng.url).startswith("sqlite"):
            Base.metadata.create_all(eng)  # dev/test; Postgres uses alembic
            ensure_sqlite_columns(eng)
        app.state.settings = settings
        app.state.session_factory = make_session_factory(eng)
        with app.state.session_factory() as s:
            seed_hubs(s)
        app.state.http = httpx.AsyncClient(timeout=20, follow_redirects=True)
        app.state.llm = build_router(settings) if llm == "auto" else llm
        if app.state.llm is None:
            log.warning("llm_unconfigured", detail="chat will return 503 until a key is set")
        if settings.webhook_secret == "change-me":
            log.warning("default_webhook_secret", detail="set WEBHOOK_SECRET")
        if settings.auth_secret == "change-me-auth":
            log.warning("default_auth_secret", detail="set AUTH_SECRET before sharing the demo")
        app.state.run_agent = run_agent_fn or run_agent
        app.state.recompute_lock = asyncio.Lock()
        app.state.eval_task = None
        mark_interrupted(app.state.session_factory)
        want = settings.scheduler_enabled if scheduler is None else scheduler
        app.state.scheduler = start_scheduler(app) if want else None
        try:
            yield
        finally:
            if app.state.scheduler:
                app.state.scheduler.shutdown(wait=False)
            if app.state.eval_task and not app.state.eval_task.done():
                app.state.eval_task.cancel()
            await app.state.http.aclose()
            eng.dispose()

    app = FastAPI(title="Weather Risk Agent API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Trace-Id"])
    app.add_middleware(TraceMiddleware)  # outermost: trace id exists for every response
    install_error_handlers(app)
    for r in (auth, chat, sessions, hubs, traces, alerts, admin, health):
        app.include_router(r.router)
    return app


app = create_app()
