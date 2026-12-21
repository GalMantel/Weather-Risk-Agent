from datetime import datetime, timedelta, timezone

import pytest

from app.analytics.common import SessionRow, StepRow, TraceRow, Window, percentile
from app.analytics.finops import compute_finops
from app.analytics.pricing import load_pricing, split_provider, step_cost
from app.analytics.usage import compute_usage

NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
SONNET, HAIKU = "anthropic:claude-sonnet-5-5", "anthropic:claude-haiku-5-5"


def step(tid, type, name, provider=None, tin=None, tout=None, lat=100, when=NOW - timedelta(hours=1)):
    return StepRow(tid, type, name, provider, lat, tin, tout, "boom" if type == "error" else None, when)


def test_percentile_nearest_rank():
    assert percentile([], 50) is None
    assert percentile([5], 95) == 5
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert percentile([10, 20, 30, 40], 75) == 30


def test_pricing_and_override():
    p = load_pricing()
    assert step_cost(p, "claude-sonnet-5-5", 1_000_000, 100_000) == (pytest.approx(3.0), True)
    assert step_cost(p, "mystery", 10, 10) == (0.0, False)
    p2 = load_pricing('{"claude-sonnet-5-5": [1, 1]}')
    assert step_cost(p2, "claude-sonnet-5-5", 1_000_000, 0)[0] == pytest.approx(1.0)
    assert load_pricing("not json")["claude-haiku-5-5"].input_per_mtok == 0.10
    assert split_provider(SONNET) == ("anthropic", "claude-sonnet-5-5")
    assert split_provider("stub") == ("stub", "stub")


def test_finops_costs_fallback_and_periods():
    w = Window(NOW, 7)
    traces = [TraceRow("t1", "s1", NOW, 1000, "ok"), TraceRow("t2", "s1", NOW, 2000, "ok"),
              TraceRow("old", "s2", NOW - timedelta(days=10), 1000, "ok")]
    steps = [
        step("t1", "llm", "plan", SONNET, 10_000, 1_000),            # 0.02 + 0.01 = 0.03
        step("t1", "tool", "rank_hubs"),
        step("t1", "llm", "answer", SONNET, 20_000, 2_000),          # 0.04 + 0.02 = 0.06
        step("t2", "error", "plan", SONNET, lat=500),
        step("t2", "llm", "plan", HAIKU, 10_000, 1_000),             # 0.001 + 0.0005
        step("t2", "llm", "answer", HAIKU, 10_000, 1_000),
        step("old", "llm", "answer", SONNET, 50_000, 0, when=NOW - timedelta(days=10)),  # prev: 0.10
    ]
    out = compute_finops(traces=traces, steps=steps, sessions={"s1": SessionRow("s1", "Title", "analyst")},
                         pricing=load_pricing(), primary_model="claude-sonnet-5-5", window=w)
    k = out["kpis"]
    assert k["spend"]["value"] == pytest.approx(0.093)
    assert k["spend"]["previous"] == pytest.approx(0.10)
    assert k["queries"]["value"] == 2 and k["cost_per_query"]["value"] == pytest.approx(0.0465)
    assert k["tokens_in"]["value"] == 50_000
    assert out["models"] == ["claude-sonnet-5-5", "claude-haiku-5-5"]
    assert out["by_model"][0]["share"] == pytest.approx(0.09 / 0.093)
    assert {r["stage"]: r["calls"] for r in out["by_stage"]} == {"answer": 2, "plan": 2}
    rel = out["reliability"]
    assert rel["fallback_queries"] == 1 and rel["fallback_rate"] == 0.5
    assert rel["failed_attempts"] == 1 and rel["failed_latency_ms"] == 500
    assert out["top_sessions"][0] == {"session_id": "s1", "title": "Title", "username": "analyst",
                                      "cost": pytest.approx(0.093), "queries": 2}
    assert len(out["daily"]) == 7 and out["daily"][-1]["total"] == pytest.approx(0.093)


def test_usage_kpis_ignore_job_traces():
    w = Window(NOW, 7)
    traces = [TraceRow("a", "s1", NOW, 1000, "ok"), TraceRow("b", "s2", NOW, 3000, "ok"),
              TraceRow("c", "s2", NOW, None, "error"), TraceRow("job", None, NOW, 9000, "ok"),
              TraceRow("p", "s1", NOW - timedelta(days=9), 2000, "ok")]
    sessions = {"s1": SessionRow("s1", "", "analyst"), "s2": SessionRow("s2", "", "admin")}
    steps = [step("a", "tool", "rank_hubs", lat=10), step("b", "tool", "rank_hubs", lat=30),
             step("b", "error", "get_current_risk"), step("c", "error", "plan", SONNET)]
    out = compute_usage(traces=traces, steps=steps, sessions=sessions, window=w)
    k = out["kpis"]
    assert k["queries"] == {"value": 3, "previous": 1, "delta": 2.0}
    assert k["active_users"]["value"] == 2 and k["success_rate"]["value"] == pytest.approx(2 / 3)
    assert k["p50_ms"]["value"] == 1000 and k["p95_ms"]["value"] == 3000
    assert out["top_tools"][0] == {"name": "rank_hubs", "calls": 2, "errors": 0, "p50_ms": 10}
    assert {e["name"] for e in out["errors"]} == {"get_current_risk", "llm:plan"}
    assert out["last_job"]["trace_id"] == "job"
