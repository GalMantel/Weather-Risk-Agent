import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.agent import schemas as S
from app.agent.orchestrator import AgentResult
from app.config import Settings
from app.db.repositories import MessageRepo, SessionRepo, TraceRepo
from app.db.session import make_engine
from app.main import create_app


class StubLLM:
    class P:
        name = "stub"
    providers = [P()]


def fake_agent(fail=False):
    async def _run(session_id, message, ctx, llm, trace_id=None):
        s = ctx.session
        if SessionRepo(s).get(session_id) is None:
            SessionRepo(s).create(title=message[:60], session_id=session_id)
        TraceRepo(s).start(trace_id, session_id)
        MessageRepo(s).add(session_id, "user", message, trace_id=trace_id)
        TraceRepo(s).add_step(trace_id, "tool", "rank_hubs", input={"hazard": "winter"},
                              output={"ok": True}, latency_ms=3)
        resp = S.AgentResponse(intent="error" if fail else "rank", answer="done")
        MessageRepo(s).add(session_id, "assistant", resp.answer, resp.model_dump(), trace_id)
        TraceRepo(s).finish(trace_id, 5, "error" if fail else "ok")
        return AgentResult(resp, trace_id, None if fail else "stub", "LLM down" if fail else None)
    return _run


def make_client(llm=StubLLM(), fail=False, login: str | None = "analyst", **settings):
    """TestClient; logged in as `login` ("analyst" | "admin" | None for anonymous)."""
    settings.setdefault("webhook_secret", "s3cret")
    app = create_app(Settings(database_url="sqlite://", **settings), engine=make_engine("sqlite://"),
                     llm=llm, run_agent_fn=fake_agent(fail), scheduler=False)
    return LoggedInClient(app, login)


class LoggedInClient(TestClient):
    def __init__(self, app, login: str | None):
        super().__init__(app)
        self._login = login

    def __enter__(self):
        c = super().__enter__()
        if self._login:
            pw = {"analyst": "analyst123", "admin": "admin123"}[self._login]
            r = self.post("/api/auth/login", json={"username": self._login, "password": pw})
            self.headers["Authorization"] = f"Bearer {r.json()['token']}"
        return c


def test_chat_shape_and_trace_header():
    with make_client() as c:
        r = c.post("/api/chat", json={"message": "rank hubs"})
        assert r.status_code == 200
        body = r.json()
        assert r.headers["X-Trace-Id"] == body["trace_id"]
        assert body["provider_used"] == "stub" and body["response"]["answer"] == "done"
        assert body["steps"][0]["name"] == "rank_hubs"
        # trace persisted and retrievable
        t = c.get(f"/api/traces/{body['trace_id']}").json()
        assert t["steps"][0]["name"] == "rank_hubs"
        sid = body["session_id"]
        assert [m["role"] for m in c.get(f"/api/sessions/{sid}/messages").json()] == ["user", "assistant"]
        assert len(c.get(f"/api/sessions/{sid}/traces").json()) == 1
        assert sid in [x["id"] for x in c.get("/api/sessions").json()]


def test_trace_id_in_logs(capsys):
    with make_client() as c:
        tid = c.get("/health").headers["X-Trace-Id"]
    assert tid in capsys.readouterr().err


def test_chat_503_when_provider_down_and_when_unconfigured():
    with make_client(fail=True) as c:
        r = c.post("/api/chat", json={"message": "hi"})
        assert r.status_code == 503 and r.json()["error"]["code"] == "llm_unavailable"
        assert r.json()["error"]["trace_id"] == r.headers["X-Trace-Id"]
    with make_client(llm=None) as c:
        assert c.post("/api/chat", json={"message": "hi"}).status_code == 503
        h = c.get("/health").json()
        assert h["llm"] == "unavailable" and h["status"] == "degraded"


def test_validation_and_not_found_use_uniform_errors():
    with make_client() as c:
        assert c.post("/api/chat", json={"message": ""}).json()["error"]["code"] == "validation_error"
        assert c.post("/api/chat", json={"message": "x", "session_id": "nope"}).status_code == 422
        assert c.get("/api/traces/zzz").json()["error"]["code"] == "trace_not_found"
        assert c.get("/api/sessions/zzz/messages").status_code == 404
        assert c.get("/api/hubs/999/scores").status_code == 404


def test_hubs_and_health():
    with make_client() as c:
        hubs = c.get("/api/hubs").json()
        assert len(hubs) == 12 and hubs[0]["exposure"] is None
        assert c.get("/health").json() == {"status": "ok", "db": "ok", "llm": "stub (no fallback)",
                                           "scheduler": False}


def test_webhook_requires_secret():
    with make_client() as c:
        assert c.post("/api/webhooks/recompute").status_code == 401
        assert c.post("/api/webhooks/recompute", headers={"X-Webhook-Secret": "bad"}).status_code == 401


def test_chat_is_rate_limited_per_user():
    with make_client(chat_rate_limit_per_min=2) as c:
        codes = [c.post("/api/chat", json={"message": "hi"}).status_code for _ in range(3)]
        assert codes == [200, 200, 429]
    with make_client(chat_rate_limit_per_min=0) as c:   # off
        assert all(c.post("/api/chat", json={"message": "hi"}).status_code == 200 for _ in range(3))


def test_prod_refuses_default_secrets_and_dev_allows():
    with pytest.raises(RuntimeError, match="auth_secret"):
        with make_client(app_env="prod"):
            pass
    with make_client(login=None, app_env="prod", auth_secret="x" * 32, webhook_secret="y" * 32,
                     demo_user_password="a-strong-one", admin_password="another-strong-one"):
        pass
    with make_client(app_env="dev"):
        pass
