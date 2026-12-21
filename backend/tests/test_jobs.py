import httpx
import pytest
import respx

from app.config import Settings
from app.db.repositories import AlertRepo, HubRepo, ScoreRepo
from app.jobs import recompute as rc
from app.jobs.alerting import should_alert
from app.scoring.service import ScoreContext


def test_should_alert_rules():
    assert not should_alert(None, None, 50, "high", 5)          # first score = baseline
    assert not should_alert(40, "moderate", 44.9, "moderate", 5)
    assert should_alert(40, "moderate", 45, "moderate", 5)      # threshold reached
    assert should_alert(40, "moderate", 35, "moderate", 5)      # drops count too
    assert should_alert(49, "moderate", 50, "high", 5)          # band change below threshold


def fake_scores(value, band="moderate", missing=None):
    cov = {"missing": missing or [], "stale": []}
    return {"scores": {h: {"score": value, "band": band, "components": {}, "data_coverage": cov}
                       for h in ("winter", "hurricane", "flood", "heat", "severe_storm", "composite")},
            "sources": []}


@pytest.fixture
def ctx(session, monkeypatch):
    async def fake_exposure(hub, kind, c):
        return {}
    monkeypatch.setattr(rc.service, "get_scores", fake_exposure)
    return ScoreContext(session=session, settings=Settings(alert_threshold=5, alert_webhook_url=""),
                        http=httpx.AsyncClient())


def patch_compute(monkeypatch, result):
    async def _c(hub, kind, ctx, store=True):
        return result
    monkeypatch.setattr(rc.service, "compute_hub", _c)


async def test_recompute_threshold_and_idempotence(ctx, monkeypatch):
    s = ctx.session
    patch_compute(monkeypatch, fake_scores(40))
    r1 = await rc.recompute_all(ctx)
    assert r1["hubs"] == 12 and r1["alerts"] == 0               # baseline only
    patch_compute(monkeypatch, fake_scores(43))
    assert (await rc.recompute_all(ctx))["alerts"] == 0         # below threshold
    patch_compute(monkeypatch, fake_scores(50, "high"))
    r3 = await rc.recompute_all(ctx)
    assert r3["alerts"] == 12 * 6
    assert (await rc.recompute_all(ctx))["alerts"] == 0         # rerun with same data: idempotent
    assert len(AlertRepo(s).recent(1000)) == 72


async def test_degraded_data_is_not_stored_or_alerted(ctx, monkeypatch):
    patch_compute(monkeypatch, fake_scores(40))
    await rc.recompute_all(ctx)
    patch_compute(monkeypatch, fake_scores(90, "extreme", missing=["nws-alerts"]))
    r = await rc.recompute_all(ctx)
    assert r["alerts"] == 0 and len(r["skipped"]) == 12
    hub = HubRepo(ctx.session).list()[0]
    assert ScoreRepo(ctx.session).latest(hub.id, "current", "composite").score == 40


@respx.mock
async def test_webhook_delivery_retries_once(ctx, monkeypatch):
    ctx.settings.alert_webhook_url = "https://hook.test/x"
    calls = []

    def flaky(request):  # every alert: first attempt 500, retry 200
        calls.append(1)
        return httpx.Response(500 if len(calls) % 2 else 200)
    route = respx.post("https://hook.test/x").mock(side_effect=flaky)
    patch_compute(monkeypatch, fake_scores(40))
    await rc.recompute_all(ctx)
    patch_compute(monkeypatch, fake_scores(60, "high"))
    r = await rc.recompute_all(ctx)
    assert r["delivered"] == 72 and route.call_count == 144
    first = AlertRepo(ctx.session).recent(1000)[-1]
    assert first.delivered and "attempt 2" in first.delivery_info


async def test_cooldown_suppresses_repeat_alerts_but_still_stores_scores(ctx, monkeypatch):
    patch_compute(monkeypatch, fake_scores(40))
    await rc.recompute_all(ctx)
    patch_compute(monkeypatch, fake_scores(60, "high"))
    assert (await rc.recompute_all(ctx))["alerts"] == 72
    patch_compute(monkeypatch, fake_scores(40))                 # flaps straight back
    r = await rc.recompute_all(ctx)
    assert r["alerts"] == 0 and r["suppressed"] == 72
    hub = HubRepo(ctx.session).list()[0]
    assert ScoreRepo(ctx.session).latest(hub.id, "current", "composite").score == 40
    ctx.settings.alert_cooldown_h = 0                           # cooldown off
    patch_compute(monkeypatch, fake_scores(60, "high"))
    assert (await rc.recompute_all(ctx))["alerts"] == 72


def test_in_cooldown_window():
    from datetime import datetime, timedelta, timezone

    from app.db.repositories import AlertDTO
    from app.jobs.alerting import in_cooldown
    now = datetime.now(timezone.utc)
    mk = lambda h: AlertDTO(1, 1, "winter", 1, 2, 1, now - timedelta(hours=h), False, "")
    assert not in_cooldown(None, now, 6)
    assert in_cooldown(mk(1), now, 6) and not in_cooldown(mk(7), now, 6) and not in_cooldown(mk(1), now, 0)


@respx.mock
async def test_webhook_body_is_hmac_signed(ctx, monkeypatch):
    import hashlib
    import hmac
    ctx.settings.alert_webhook_url = "https://hook.test/x"
    ctx.settings.webhook_secret = "topsecret"
    seen = []
    respx.post("https://hook.test/x").mock(side_effect=lambda r: (seen.append(r), httpx.Response(200))[1])
    patch_compute(monkeypatch, fake_scores(40))
    await rc.recompute_all(ctx)
    patch_compute(monkeypatch, fake_scores(60, "high"))
    await rc.recompute_all(ctx)
    req = seen[0]
    want = "sha256=" + hmac.new(b"topsecret", req.content, hashlib.sha256).hexdigest()
    assert req.headers["X-Signature"] == want
