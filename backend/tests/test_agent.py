import httpx
import pytest

from app.agent import schemas as S
from app.agent.llm.router import LLMRouter
from app.agent.orchestrator import reconcile, run_agent
from app.agent.tools import execute_tool
from app.config import Settings
from app.db.repositories import MessageRepo, TraceRepo
from app.scoring.service import ScoreContext
from tests.fakes import FakeProvider, no_sleep
from datetime import date

NRI_KEYS = ["HRCN_AFREQ", "CFLD_AFREQ", "IFLD_AFREQ", "HWAV_AFREQ", "TRND_AFREQ", "HAIL_AFREQ",
            "SWND_AFREQ", "WNTW_AFREQ", "ISTM_AFREQ"]


def archive_daily(snow):
    n = 3652
    return {"time": list(range(n)), "snowfall_sum": [snow] * n, "temperature_2m_min": [0.0] * n,
            "temperature_2m_max": [20.0] * n, "precipitation_sum": [1.0] * n,
            "wind_gusts_10m_max": [30.0] * n}


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "archive-api" in url:
        lat = float(request.url.params["latitude"])
        # Denver/Chicago/Minneapolis snowy-ish; others dry
        snow = 5.0 if lat > 38 else 0.0
        n = 3652 if "2016" in url or "2026" in url else 365
        d = archive_daily(snow)
        if n == 365:
            d = {k: v[:365] for k, v in d.items()}
        return httpx.Response(200, json={"daily": d})
    if "api.open-meteo" in url:
        return httpx.Response(200, json={"daily": {
            "snowfall_sum": [1.0] * 7, "precipitation_sum": [2.0] * 7,
            "temperature_2m_max": [25.0] * 7, "wind_gusts_10m_max": [30.0] * 7}})
    if "weather.gov" in url:
        return httpx.Response(200, json={"features": [
            {"properties": {"event": "Winter Storm Warning", "severity": "Severe"}}]})
    return httpx.Response(404)


@pytest.fixture
async def ctx(session):
    nri = {h: {"STCOFIPS": h, **{k: "40" for k in NRI_KEYS}}
           for h in ["53033", "08031", "48113", "48201", "12086", "13121", "17031", "27053",
                     "26163", "29095", "36061", "04013"]}
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        yield ScoreContext(session, Settings(), http, today=lambda: date(2026, 6, 1), nri_snapshot=nri)


async def test_rank_and_unknown_hub(ctx):
    r = await execute_tool(ctx, "rank_hubs", {"hazard": "winter", "region": "Midwest", "top_n": 3})
    assert r.ok and len(r.scores) == 3 and r.scores[0].score >= r.scores[1].score
    assert {s.hub for s in r.scores} <= {"chicago", "minneapolis", "detroit", "kansas-city"}
    bad = await execute_tool(ctx, "get_risk_score", {"hub": "paris"})
    assert not bad.ok and "not one of" in bad.error
    inv = await execute_tool(ctx, "rank_hubs", {"top_n": 99})
    assert not inv.ok and "invalid arguments" in inv.error
    assert not (await execute_tool(ctx, "nope", {})).ok


async def test_current_risk_uses_alerts(ctx):
    r = await execute_tool(ctx, "get_current_risk", {"hub": "denver"})
    assert r.ok and r.data["top_hazard"] == "winter" and r.data["overall"]["score"] == 70


async def test_climate_stats_and_history(ctx):
    r = await execute_tool(ctx, "get_climate_stats", {"hub": "denver", "metric": "snow_day_pct"})
    assert r.ok and r.data["year"] == 2025 and r.data["value"] == 100.0
    assert ">= 1 cm" in r.data["definition"] and "calendar year 2025" in r.evidence[0].period
    assert ">= 1 cm" in r.evidence[0].metric
    await execute_tool(ctx, "get_risk_score", {"hub": "denver", "hazard": "winter"})
    h = await execute_tool(ctx, "get_score_history", {"hub": "denver", "hazard": "winter", "days": 7})
    assert len(h.data["series"]["exposure"]) == 1


async def test_exposure_cached_in_db(ctx):
    a = await execute_tool(ctx, "get_risk_score", {"hub": "chicago", "hazard": "composite"})
    b = await execute_tool(ctx, "get_risk_score", {"hub": "chicago", "hazard": "composite"})
    assert a.scores[0].score == b.scores[0].score and a.data_coverage["missing"] == []


def test_reconcile_overrides_numbers_and_drops_unbacked():
    truth = S.ToolResult(tool="rank_hubs", scores=[S.ScoreResult(
        hub="denver", hazard="winter", kind="exposure", score=61.2, band="High")],
        evidence=[S.Evidence(source="x", metric="m", value="61.2")],
        data_coverage={"missing": [], "stale": ["open-meteo-archive"]})
    resp = S.AgentResponse(intent="rank", answer="a", confidence="high", evidence=[
        S.Evidence(source="llm", metric="invented", value="1")], ranking=[
        S.RankedHub(hub="denver", hazard="winter", score=99, band="Severe"),
        S.RankedHub(hub="paris", hazard="winter", score=5, band="Low")])
    out = reconcile(resp, [truth])
    assert [(r.hub, r.score, r.band) for r in out.ranking] == [("denver", 61.2, "High")]
    assert out.evidence[0].source == "x" and out.confidence == "medium"


async def test_orchestrator_end_to_end_with_followup(ctx):
    plan = S.AgentPlan(intent="rank", hazards=["winter"], tool_calls=[
        S.make_tool_call("rank_hubs", {"hazard": "winter", "region": "Midwest", "top_n": 2})])
    ans = S.AgentResponse(intent="rank", answer="Chicago leads.", confidence="high",
                          ranking=[S.RankedHub(hub="chicago", hazard="winter", score=1, band="Low")])
    p = FakeProvider("fake", [plan, ans, S.AgentPlan(intent="clarify"),
                              S.AgentResponse(intent="clarify", answer="Which hub?")])
    router = LLMRouter(p, sleep=no_sleep)
    res = await run_agent("s1", "Which Midwest hub has the most winter risk?", ctx, router)
    assert res.provider_used == "fake" and res.response.ranking[0].score != 1
    trace = TraceRepo(ctx.session).get(res.trace_id)
    assert trace.status == "ok" and [s.type for s in trace.steps] == ["llm", "tool", "llm"]
    await run_agent("s1", "and Chicago?", ctx, router)
    # follow-up call saw prior history
    assert any("Midwest" in m["content"] for m in p.calls[2] if m["role"] == "user")
    assert len(MessageRepo(ctx.session).all("s1")) == 4


async def test_tool_results_carried_into_followup(ctx):
    plan = S.AgentPlan(intent="rank", tool_calls=[
        S.make_tool_call("rank_hubs", {"hazard": "winter", "region": "Midwest", "top_n": 2}),
        S.make_tool_call("get_risk_score", {"hub": "chicago", "hazard": "winter"})])
    p = FakeProvider("fake", [plan, S.AgentResponse(intent="rank", answer="Chicago leads."),
                              S.AgentPlan(intent="explain"), S.AgentResponse(intent="explain", answer="ok")])
    router = LLMRouter(p, sleep=no_sleep)
    res = await run_agent("s4", "Which Midwest hub has the most winter risk?", ctx, router)
    trace = TraceRepo(ctx.session).get(res.trace_id)
    assert [s.name for s in trace.steps if s.type == "tool"] == ["rank_hubs", "get_risk_score"]  # plan order
    stored = MessageRepo(ctx.session).all("s4")[-1].structured_json
    assert [c["tool"] for c in stored["tool_context"]] == ["rank_hubs", "get_risk_score"]
    await run_agent("s4", "why is that?", ctx, router)
    prior = [m["content"] for m in p.calls[2] if m["role"] == "assistant"][0]
    assert "Tool results from this earlier turn" in prior and "chicago/winter/exposure=" in prior


async def test_orchestrator_no_llm_or_all_fail(ctx):
    r = await run_agent("s2", "hi", ctx, None)
    assert r.error and r.response.confidence == "low"
    from app.agent.llm.base import LLMError
    router = LLMRouter(FakeProvider("a", [LLMError("x", True)] * 2), sleep=no_sleep)
    r = await run_agent("s3", "hi", ctx, router)
    assert r.error and TraceRepo(ctx.session).get(r.trace_id).status == "error"
