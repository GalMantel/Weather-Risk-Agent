import subprocess
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, inspect

from app.db import repositories as r
from app.db.seed import HUBS, seed_hubs


def test_seed_is_idempotent(session):
    assert len(r.HubRepo(session).list()) == 12
    assert seed_hubs(session) == 0
    assert len(r.HubRepo(session).list()) == 12


def test_midwest_hubs(session):
    names = {h.city for h in r.HubRepo(session).list("midwest")}
    assert names == {"Chicago", "Minneapolis", "Detroit", "Kansas City"}


def test_hub_lookup_and_coastal(session):
    repo = r.HubRepo(session)
    assert repo.get_by_slug("miami").coastal is True
    assert repo.get_by_slug("denver").coastal is False
    assert repo.get_by_slug("nope") is None
    assert {h[0] for h in HUBS} == {h.slug for h in repo.list()}


def test_conversation_history_roundtrip(session):
    sessions, msgs = r.SessionRepo(session), r.MessageRepo(session)
    s = sessions.create("Denver snow")
    for i in range(5):
        msgs.add(s.id, "user" if i % 2 == 0 else "assistant", f"m{i}",
                 structured_json={"i": i} if i % 2 else None, trace_id=f"t{i}")
    assert [x.content for x in msgs.last_n(s.id, 3)] == ["m2", "m3", "m4"]
    assert len(msgs.all(s.id)) == 5
    assert msgs.all(s.id)[1].structured_json == {"i": 1}
    assert sessions.get(s.id).title == "Denver snow"
    assert sessions.get("missing") is None


def test_score_history(session):
    hub = r.HubRepo(session).get_by_slug("denver")
    scores = r.ScoreRepo(session)
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for i, v in enumerate([10, 20, 30]):
        scores.add(hub.id, "current", "winter", v, "Low", computed_at=t0 + timedelta(days=i))
    scores.add(hub.id, "exposure", "winter", 77, "Severe")
    assert scores.latest(hub.id, "current", "winter").score == 30
    assert [s.score for s in scores.history(hub.id, "current", "winter")] == [10, 20, 30]
    since = t0 + timedelta(days=1)
    assert [s.score for s in scores.history(hub.id, "current", "winter", since)] == [20, 30]
    assert scores.latest(hub.id, "exposure", "winter").score == 77
    assert scores.latest(hub.id, "exposure", "heat") is None
    assert scores.latest_for_all_hubs("current", "winter")[hub.id].score == 30


def test_cache_ttl_and_stale(session):
    now = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    cache = r.CacheRepo(session, clock=lambda: now[0])
    key = r.make_cache_key("open-meteo", {"lat": 1, "lon": 2})
    assert key == r.make_cache_key("open-meteo", {"lon": 2, "lat": 1})  # order-independent
    assert cache.get(key) is None
    cache.put(key, "open-meteo", {"a": 1}, ttl_seconds=60)
    assert cache.get(key).payload == {"a": 1} and not cache.get(key).stale
    now[0] += timedelta(seconds=61)
    assert cache.get(key) is None
    stale = cache.get(key, allow_stale=True)
    assert stale.stale and stale.payload == {"a": 1}
    cache.put(key, "open-meteo", {"a": 2}, ttl_seconds=60)  # refresh overwrites
    assert cache.get(key).payload == {"a": 2}


def test_trace_steps_ordered(session):
    traces = r.TraceRepo(session)
    traces.start("t1", "s1")
    traces.add_step("t1", "llm", "plan", provider="anthropic", latency_ms=120, tokens_in=10, tokens_out=5)
    traces.add_step("t1", "tool", "rank_hubs", input={"hazard": "winter"}, output={"n": 4})
    traces.add_step("t1", "error", "llm", provider="anthropic", error="429")
    traces.finish("t1", 500)
    t = traces.get("t1")
    assert [s.seq for s in t.steps] == [1, 2, 3]
    assert t.steps[1].input == {"hazard": "winter"}
    assert t.status == "ok" and t.duration_ms == 500
    assert [x.trace_id for x in traces.for_session("s1")] == ["t1"]
    assert traces.get("none") is None


def test_alerts(session):
    hub = r.HubRepo(session).get_by_slug("miami")
    alerts = r.AlertRepo(session)
    a = alerts.add(hub.id, "hurricane", 20.0, 31.5)
    assert a.delta == 11.5
    alerts.mark_delivered(a.id, "webhook 200")
    assert alerts.recent()[0].delivered is True


def test_migration_up_down(tmp_path):
    url = f"sqlite:///{(tmp_path / 'mig.db').as_posix()}"
    def run(*args):
        subprocess.run([sys.executable, "-m", "alembic", "-x", f"url={url}", *args],
                       check=True, capture_output=True)
    run("upgrade", "head")
    tables = set(inspect(create_engine(url)).get_table_names())
    assert {"hubs", "sessions", "messages", "risk_scores", "api_cache",
            "traces", "trace_steps", "alerts"} <= tables
    run("downgrade", "base")
    assert "hubs" not in set(inspect(create_engine(url)).get_table_names())


def test_trace_payload_truncated(session):
    traces = r.TraceRepo(session)
    traces.start("big")
    step = traces.add_step("big", "tool", "x", output={"blob": "a" * 50_000})
    assert step.output["_truncated"] is True and len(step.output["preview"]) == r.MAX_PAYLOAD_BYTES


async def test_cached_fetch_stale_fallback(session):
    from datetime import datetime, timedelta, timezone
    from app.data.cache import cached_fetch

    now = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    repo = r.CacheRepo(session, clock=lambda: now[0])
    calls = []

    async def ok():
        calls.append(1)
        return {"v": 1}

    async def boom():
        raise RuntimeError("down")

    assert await cached_fetch(repo, "nws-alerts", {"a": 1}, ok) == ({"v": 1}, {"cached": False, "stale": False})
    assert (await cached_fetch(repo, "nws-alerts", {"a": 1}, ok))[1]["cached"] and len(calls) == 1
    now[0] += timedelta(hours=1)
    assert await cached_fetch(repo, "nws-alerts", {"a": 1}, boom) == ({"v": 1}, {"cached": True, "stale": True})
