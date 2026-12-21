"""Runs eval cases through the real agent and stores graded results.

Used by the admin API (background task, one run at a time) and by `make eval` (CLI).
`state` is anything with: session_factory, settings, http, llm, run_agent (app.state fits).
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import timezone

from sqlalchemy import select, update

from app.analytics.pricing import load_pricing, split_provider, step_cost
from app.db import models as m
from app.db.repositories import SessionRepo, TraceRepo
from app.evals.grading import EvalCase, Observed, grade, load_cases, summarize
from app.observability.logging import get_logger
from app.scoring.service import ScoreContext

log = get_logger("evals")
EVAL_USER = "eval-bot"


def primary_model(state) -> str:
    llm = getattr(state, "llm", None)
    if llm is not None and getattr(llm, "providers", None):
        p = llm.providers[0]
        return getattr(p, "model", "") or p.name
    return ""


def create_run(state, triggered_by: str, cases: list[EvalCase]) -> str:
    run_id = str(uuid.uuid4())
    with state.session_factory() as s:
        s.add(m.EvalRun(id=run_id, status="running", triggered_by=triggered_by,
                        model=primary_model(state), total=len(cases)))
        s.commit()
    return run_id


async def run_case(state, case: EvalCase, pricing) -> dict:
    deadline = state.settings.agent_deadline_s
    with state.session_factory() as s:
        session_id = str(uuid.uuid4())
        SessionRepo(s).create(title=f"[eval] {case.id}", session_id=session_id, username=EVAL_USER)
        ctx = ScoreContext(session=s, settings=state.settings, http=state.http)
        trace_ids: list[str] = []
        row = {"case_id": case.id, "category": case.category, "question": case.question,
               "passed": False, "score": 0.0, "checks": [], "intent": None, "tools": [], "answer": "",
               "latency_ms": None, "cost_usd": 0.0, "trace_id": None, "error": None}
        try:
            for msg in case.setup:
                r = await asyncio.wait_for(state.run_agent(session_id, msg, ctx, state.llm,
                                                           trace_id=str(uuid.uuid4())), timeout=deadline)
                trace_ids.append(r.trace_id)
            res = await asyncio.wait_for(state.run_agent(session_id, case.question, ctx, state.llm,
                                                         trace_id=str(uuid.uuid4())), timeout=deadline)
            trace_ids.append(res.trace_id)
        except asyncio.TimeoutError:
            row["error"] = f"timed out after {deadline:.0f}s"
            res = None

        traces = [t for t in (TraceRepo(s).get(t) for t in trace_ids) if t]
        for t in traces:
            for st in t.steps:
                if st.type == "llm" and st.provider:
                    row["cost_usd"] += step_cost(pricing, split_provider(st.provider)[1],
                                                 st.tokens_in, st.tokens_out)[0]
        if res is None:
            return row
        last = traces[-1] if traces else None
        tools = [st.name for st in (last.steps if last else []) if st.type in ("tool", "error") and not st.provider]
        resp = res.response
        row.update(trace_id=res.trace_id, intent=resp.intent, tools=tools, answer=resp.answer,
                   latency_ms=last.duration_ms if last else None)
        if res.error:
            row["error"] = res.error
            return row
        obs = Observed(intent=resp.intent, answer=resp.answer, ranking_hubs=[r.hub for r in resp.ranking],
                       tools=tools, assumptions=resp.assumptions, limitations=resp.limitations,
                       latency_ms=row["latency_ms"])
        row["checks"] = grade(case.expect, obs)
        row["passed"], row["score"] = summarize(row["checks"])
        return row


async def execute_run(state, run_id: str, cases: list[EvalCase]) -> None:
    pricing = load_pricing(state.settings.model_pricing_json)
    try:
        for case in cases:
            try:
                row = await run_case(state, case, pricing)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # one broken case must not kill the run
                log.exception("eval_case_failed", case=case.id)
                row = {"case_id": case.id, "category": case.category, "question": case.question,
                       "passed": False, "score": 0.0, "checks": [], "tools": [], "answer": "",
                       "cost_usd": 0.0, "error": f"{type(e).__name__}: {e}"}
            with state.session_factory() as s:
                s.add(m.EvalResult(run_id=run_id, **row))
                run = s.get(m.EvalRun, run_id)
                run.completed += 1
                run.passed += int(row["passed"])
                run.cost_usd += row["cost_usd"]
                s.commit()
            log.info("eval_case_done", case=case.id, passed=row["passed"], score=round(row["score"], 2))
        _finish(state, run_id, "completed")
    except asyncio.CancelledError:
        _finish(state, run_id, "cancelled")
        raise
    except Exception as e:
        log.exception("eval_run_failed")
        _finish(state, run_id, "failed", f"{type(e).__name__}: {e}")


def _finish(state, run_id: str, status: str, error: str | None = None) -> None:
    with state.session_factory() as s:
        run = s.get(m.EvalRun, run_id)
        if run is None:
            return
        rows = list(s.scalars(select(m.EvalResult).where(m.EvalResult.run_id == run_id)))
        lat = [r.latency_ms for r in rows if r.latency_ms is not None]
        run.status, run.error, run.finished_at = status, error, m.utcnow()
        run.score = sum(r.score for r in rows) / len(rows) if rows else None
        run.avg_latency_ms = int(sum(lat) / len(lat)) if lat else None
        s.commit()


def mark_interrupted(session_factory) -> None:
    """Runs still 'running' at startup died with the previous process."""
    with session_factory() as s:
        s.execute(update(m.EvalRun).where(m.EvalRun.status == "running")
                  .values(status="failed", error="interrupted (server restarted)", finished_at=m.utcnow()))
        s.commit()


def select_cases(case_ids: list[str] | None) -> list[EvalCase]:
    cases = load_cases()
    if case_ids:
        wanted = set(case_ids)
        cases = [c for c in cases if c.id in wanted]
    return cases


def iso(dt) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()
