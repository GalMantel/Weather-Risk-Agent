"""FinOps: estimated LLM spend from recorded token counts x the per-model price table."""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from app.analytics.common import SessionRow, StepRow, TraceRow, Window, kpi, utc
from app.analytics.pricing import Price, split_provider, step_cost


def compute_finops(*, traces: Iterable[TraceRow], steps: Iterable[StepRow], sessions: dict[str, SessionRow],
                   pricing: dict[str, Price], primary_model: str | None, window: Window,
                   cache_sources: Iterable[tuple[str, bool]] = ()) -> dict:
    traces = {t.trace_id: t for t in traces}
    steps = list(steps)
    first_day = window.dates()[0]

    def bucket(t) -> str:
        return max(utc(t).date(), first_day).isoformat()

    cur_cost = prev_cost = 0.0
    cur_tin = cur_tout = prev_tin = prev_tout = 0
    cur_queries: set[str] = set()
    prev_queries: set[str] = set()
    daily_cost: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    daily_tokens: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    daily_queries: dict[str, set[str]] = defaultdict(set)
    by_model: dict[str, dict] = {}
    by_stage: dict[str, dict] = defaultdict(lambda: {"cost": 0.0, "calls": 0, "tokens_in": 0, "tokens_out": 0})
    per_session: dict[str, dict] = defaultdict(lambda: {"cost": 0.0, "queries": set()})
    per_trace_models: dict[str, set[str]] = defaultdict(set)
    unpriced: set[str] = set()
    failed = {"attempts": 0, "latency_ms": 0}
    failed_by_model: dict[str, int] = defaultdict(int)

    for st in steps:
        if not st.provider:
            continue  # tool / data steps carry no LLM spend
        provider, model = split_provider(st.provider)
        is_cur = window.current(st.created_at)
        if st.type == "error":
            if is_cur:
                failed["attempts"] += 1
                failed["latency_ms"] += st.latency_ms or 0
                failed_by_model[model] += 1
            continue
        if st.type != "llm":
            continue
        cost, priced = step_cost(pricing, model, st.tokens_in, st.tokens_out)
        if not priced:
            unpriced.add(model)
        if window.previous(st.created_at):
            prev_cost += cost
            prev_tin += st.tokens_in or 0
            prev_tout += st.tokens_out or 0
            prev_queries.add(st.trace_id)
            continue
        if not is_cur:
            continue
        day = bucket(st.created_at)
        cur_cost += cost
        cur_tin += st.tokens_in or 0
        cur_tout += st.tokens_out or 0
        cur_queries.add(st.trace_id)
        daily_cost[day][model] += cost
        daily_tokens[day][0] += st.tokens_in or 0
        daily_tokens[day][1] += st.tokens_out or 0
        daily_queries[day].add(st.trace_id)
        m = by_model.setdefault(model, {"model": model, "provider": provider, "cost": 0.0, "calls": 0,
                                        "tokens_in": 0, "tokens_out": 0, "latency_ms": 0})
        m["cost"] += cost
        m["calls"] += 1
        m["tokens_in"] += st.tokens_in or 0
        m["tokens_out"] += st.tokens_out or 0
        m["latency_ms"] += st.latency_ms or 0
        stage = by_stage[st.name]
        stage["cost"] += cost
        stage["calls"] += 1
        stage["tokens_in"] += st.tokens_in or 0
        stage["tokens_out"] += st.tokens_out or 0
        per_trace_models[st.trace_id].add(model)
        tr = traces.get(st.trace_id)
        if tr and tr.session_id:
            per_session[tr.session_id]["cost"] += cost
            per_session[tr.session_id]["queries"].add(st.trace_id)

    models = sorted(by_model, key=lambda k: -by_model[k]["cost"])
    daily = []
    for d in window.dates():
        key = d.isoformat()
        daily.append({"date": key, "costs": {m: round(daily_cost[key].get(m, 0.0), 6) for m in models},
                      "total": round(sum(daily_cost[key].values()), 6),
                      "tokens_in": daily_tokens[key][0], "tokens_out": daily_tokens[key][1],
                      "queries": len(daily_queries[key])})

    n_cur, n_prev = len(cur_queries), len(prev_queries)
    fallback_queries = sum(1 for ms in per_trace_models.values()
                           if primary_model and any(m != primary_model for m in ms))
    model_rows = []
    for k in models:
        m = by_model[k]
        model_rows.append({**m, "cost": round(m["cost"], 6),
                           "share": (m["cost"] / cur_cost) if cur_cost else 0.0,
                           "avg_latency_ms": round(m["latency_ms"] / m["calls"]) if m["calls"] else None,
                           "is_primary": k == primary_model})
    for m in model_rows:
        m.pop("latency_ms")

    top_sessions = sorted(per_session.items(), key=lambda kv: -kv[1]["cost"])[:5]
    cache: dict[str, dict] = defaultdict(lambda: {"entries": 0, "fresh": 0})
    for source, fresh in cache_sources:
        cache[source]["entries"] += 1
        cache[source]["fresh"] += int(fresh)

    return {
        "days": window.days,
        "kpis": {
            "spend": kpi(round(cur_cost, 6), round(prev_cost, 6)),
            "projected_30d": round(cur_cost / window.days * 30, 4) if window.days else 0.0,
            "cost_per_query": kpi(cur_cost / n_cur if n_cur else None, prev_cost / n_prev if n_prev else None),
            "queries": kpi(n_cur, n_prev),
            "tokens_in": kpi(cur_tin, prev_tin),
            "tokens_out": kpi(cur_tout, prev_tout),
        },
        "models": models,
        "daily": daily,
        "by_model": model_rows,
        "by_stage": [{"stage": k, **{kk: (round(vv, 6) if kk == "cost" else vv) for kk, vv in v.items()}}
                     for k, v in sorted(by_stage.items(), key=lambda kv: -kv[1]["cost"])],
        "reliability": {
            "primary_model": primary_model,
            "fallback_rate": fallback_queries / n_cur if n_cur else 0.0,
            "fallback_queries": fallback_queries,
            "failed_attempts": failed["attempts"],
            "failed_latency_ms": failed["latency_ms"],
            "failed_by_model": [{"model": k, "count": v} for k, v in sorted(failed_by_model.items(), key=lambda kv: -kv[1])],
        },
        "top_sessions": [{"session_id": sid, "title": getattr(sessions.get(sid), "title", "") or "Untitled",
                          "username": getattr(sessions.get(sid), "username", None),
                          "cost": round(v["cost"], 6), "queries": len(v["queries"])}
                         for sid, v in top_sessions],
        "pricing": [{"model": k, "input_per_mtok": p.input_per_mtok, "output_per_mtok": p.output_per_mtok,
                     "in_use": k in by_model} for k, p in sorted(pricing.items())],
        "unpriced_models": sorted(unpriced),
        "cache": [{"source": k, **v} for k, v in sorted(cache.items())],
    }
