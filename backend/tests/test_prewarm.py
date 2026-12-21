from app.config import Settings
from app.db.repositories import HubRepo, ScoreRepo
from app.db.session import make_session_factory, normalize_url
from app.jobs import prewarm as pw


def test_normalize_url():
    assert normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"


async def test_prewarm_computes_missing_hubs_only_and_survives_failures(session, monkeypatch):
    hubs = HubRepo(session).list()
    calls = []

    async def fake_get_scores(hub, kind, ctx):
        calls.append(hub.slug)
        if hub.slug == "denver":
            raise RuntimeError("archive down")
        ScoreRepo(ctx.session).add(hub.id, "exposure", "composite", 10, "Low", {}, {}, "v2")

    monkeypatch.setattr(pw.service, "get_scores", fake_get_scores)
    factory = make_session_factory(session.get_bind())
    res = await pw.prewarm(factory, Settings(), None, pause_s=0)
    assert res["failed"] == ["denver"] and len(res["warm"]) == len(hubs) - 1
    calls.clear()
    res = await pw.prewarm(factory, Settings(), None, pause_s=0)
    assert calls == ["denver"]                       # warm hubs are not recomputed
