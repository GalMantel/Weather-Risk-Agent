import time

from app.auth import User, decode_token, issue_token
from app.config import Settings
from tests.test_api import make_client


def test_login_and_me():
    with make_client(login=None) as c:
        bad = c.post("/api/auth/login", json={"username": "admin", "password": "nope"})
        assert bad.status_code == 401 and bad.json()["error"]["code"] == "invalid_credentials"
        ok = c.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).json()
        assert ok["user"] == {"username": "admin", "role": "admin", "display_name": "Administrator"}
        me = c.get("/api/auth/me", headers={"Authorization": f"Bearer {ok['token']}"}).json()
        assert me["role"] == "admin"


def test_protected_routes_need_a_token_but_health_does_not():
    with make_client(login=None) as c:
        for path in ("/api/hubs", "/api/sessions", "/api/alerts", "/api/auth/me", "/api/admin/finops"):
            r = c.get(path)
            assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized", path
        assert c.post("/api/chat", json={"message": "hi"}).status_code == 401
        assert c.get("/api/hubs", headers={"Authorization": "Bearer garbage"}).status_code == 401
        assert c.get("/health").status_code == 200


def test_tampered_and_expired_tokens_are_rejected():
    s = Settings(auth_secret="k")
    tok = issue_token(s, User("analyst", "user"))
    assert decode_token(s, tok) == User("analyst", "user")
    payload, sig = tok.split(".")
    assert decode_token(s, payload + "." + sig[:-2] + "AA") is None
    assert decode_token(Settings(auth_secret="other"), tok) is None
    assert decode_token(s, tok, now=time.time() + 13 * 3600) is None  # ttl 12h


def test_admin_routes_are_admin_only():
    with make_client(login="analyst") as c:
        for path in ("/api/admin/dashboard", "/api/admin/finops", "/api/admin/evals"):
            r = c.get(path)
            assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden", path
    with make_client(login="admin") as c:
        for path in ("/api/admin/dashboard", "/api/admin/finops", "/api/admin/evals", "/api/admin/evals/cases"):
            assert c.get(path).status_code == 200, path


def test_sessions_are_scoped_to_their_owner():
    with make_client(login="analyst") as analyst:
        sid = analyst.post("/api/chat", json={"message": "rank hubs"}).json()["session_id"]
        # Admin login on the same app sees it; a second (non-owner) identity does not.
        admin_tok = analyst.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).json()["token"]
        admin = {"Authorization": f"Bearer {admin_tok}"}
        sess = analyst.get("/api/sessions", headers=admin).json()
        assert sid in [x["id"] for x in sess] and sess[0]["username"] == "analyst"
        assert analyst.get(f"/api/sessions/{sid}/messages", headers=admin).status_code == 200
        assert analyst.get(f"/api/sessions/{sid}/messages").status_code == 200

    with make_client(login="admin", demo_user="other", demo_user_password="pw") as c:
        sid = c.post("/api/chat", json={"message": "admin question"}).json()["session_id"]
        tok = c.post("/api/auth/login", json={"username": "other", "password": "pw"}).json()["token"]
        other = {"Authorization": f"Bearer {tok}"}
        assert sid not in [x["id"] for x in c.get("/api/sessions", headers=other).json()]
        assert c.get(f"/api/sessions/{sid}/messages", headers=other).status_code == 404
        r = c.post("/api/chat", json={"message": "hijack", "session_id": sid}, headers=other)
        assert r.status_code == 404
