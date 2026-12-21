"""Operational usage dashboard: queries, users, latency, tools, errors."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Iterable

from app.analytics.common import SessionRow, StepRow, TraceRow, Window, kpi, percentile, utc

LEGACY = "(pre-login sessions)"


def compute_usage(*, traces: Iterable[TraceRow], steps: Iterable[StepRow], sessions: dict[str, SessionRow],
                  window: Window) -> dict:
    traces = list(traces)
    chat = [t for t in traces if t.session_id]            # agent traces; jobs have no session
    jobs = [t for t in traces if not t.session_id]
    cur = [t for t in chat if window.current(t.started_at)]
    prev = [t for t in chat if window.previous(t.started_at)]
    cur_ids = {t.trace_id for t in cur}
    first_day = window.dates()[0]

    def users(ts: list[TraceRow]) -> set[str]:
        return {getattr(sessions.get(t.session_id), "username", None) or LEGACY for t in ts}

    def success(ts: list[TraceRow]) -> float | None:
        done = [t for t in ts if t.status in ("ok", "error")]
        return sum(t.status == "ok" for t in done) / len(done) if done else None

    def lat(ts: list[TraceRow], p: float) -> float | None:
        return percentile([t.duration_ms for t in ts if t.duration_ms is not None and t.status == "ok"], p)

    by_day: dict[str, list[TraceRow]] = defaultdict(list)
    for t in cur:
        by_day[max(utc(t.started_at).date(), first_day).isoformat()].append(t)
    daily = []
    for d in window.dates():
        ts = by_day[d.isoformat()]
        daily.append({"date": d.isoformat(), "queries": len(ts),
                      "errors": sum(t.status == "error" for t in ts),
                      "users": len(users(ts)) if ts else 0,
                      "p50_ms": lat(ts, 50), "p95_ms": lat(ts, 95)})

    tools: dict[str, dict] = defaultdict(lambda: {"calls": 0, "errors": 0, "latency": []})
    errors: Counter[str] = Counter()
    for st in steps:
        if st.trace_id not in cur_ids:
            continue
        if st.type == "error":
            errors[st.name if not st.provider else f"llm:{st.name}"] += 1
        if st.type in ("tool", "error") and not st.provider:
            row = tools[st.name]
            row["calls"] += 1
            row["errors"] += st.type == "error"
            if st.latency_ms is not None:
                row["latency"].append(st.latency_ms)
    top_tools = sorted(({"name": k, "calls": v["calls"], "errors": v["errors"],
                         "p50_ms": percentile(v["latency"], 50)} for k, v in tools.items()),
                       key=lambda r: -r["calls"])

    per_user: Counter[str] = Counter(getattr(sessions.get(t.session_id), "username", None) or LEGACY
                                     for t in cur)
    hours: Counter[int] = Counter(utc(t.started_at).hour for t in cur)
    last_job = max(jobs, key=lambda t: utc(t.started_at), default=None)

    return {
        "days": window.days,
        "kpis": {
            "queries": kpi(len(cur), len(prev)),
            "sessions": kpi(len({t.session_id for t in cur}), len({t.session_id for t in prev})),
            "active_users": kpi(len(users(cur)) if cur else 0, len(users(prev)) if prev else 0),
            "success_rate": kpi(success(cur), success(prev)),
            "p50_ms": kpi(lat(cur, 50), lat(prev, 50)),
            "p95_ms": kpi(lat(cur, 95), lat(prev, 95)),
        },
        "daily": daily,
        "top_tools": top_tools[:8],
        "errors": [{"name": k, "count": v} for k, v in errors.most_common(6)],
        "by_user": [{"username": k, "queries": v} for k, v in per_user.most_common()],
        "by_hour": [{"hour": h, "queries": hours.get(h, 0)} for h in range(24)],
        "last_job": None if last_job is None else {
            "trace_id": last_job.trace_id, "started_at": utc(last_job.started_at).isoformat(),
            "status": last_job.status, "duration_ms": last_job.duration_ms},
    }
