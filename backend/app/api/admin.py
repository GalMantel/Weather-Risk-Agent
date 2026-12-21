"""Admin-only analytics: usage dashboard and FinOps (estimated LLM spend)."""
from __future__ import annotations

import asyncio
from collections import Counter

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.common import SessionRow, StepRow, TraceRow, Window, utc
from app.analytics.finops import compute_finops
from app.analytics.pricing import load_pricing
from app.analytics.usage import compute_usage
from app.api.deps import get_db
from app.api.errors import ApiError
from app.auth import User, require_admin
from app.db import models as m
from app.db.repositories import AlertRepo, HubRepo, ScoreRepo
from app.evals.grading import load_cases
from app.evals.runner import create_run, execute_run, iso, select_cases

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

BANDS = ["Low", "Moderate", "High", "Severe"]


def _load(s: Session, window: Window) -> tuple[list[TraceRow], list[StepRow], dict[str, SessionRow]]:
    since = window.prev_start
    traces = [TraceRow(t.trace_id, t.session_id, utc(t.started_at), t.duration_ms, t.status)
              for t in s.scalars(select(m.Trace).where(m.Trace.started_at >= since))]
    q = (select(m.TraceStep.trace_id, m.TraceStep.type, m.TraceStep.name, m.TraceStep.provider,
                m.TraceStep.latency_ms, m.TraceStep.tokens_in, m.TraceStep.tokens_out, m.TraceStep.error,
                m.TraceStep.created_at)
         .where(m.TraceStep.created_at >= since))
    steps = [StepRow(*r[:8], utc(r[8])) for r in s.execute(q)]
    ids = {t.session_id for t in traces if t.session_id}
    sessions = {r.id: SessionRow(r.id, r.title, r.username)
                for r in s.scalars(select(m.ChatSession).where(m.ChatSession.id.in_(ids)))} if ids else {}
    return traces, steps, sessions


def _primary_model(request: Request) -> str | None:
    llm = request.app.state.llm
    if llm is not None and getattr(llm, "providers", None):
        p = llm.providers[0]
        return getattr(p, "model", "") or p.name
    return request.app.state.settings.anthropic_model or None


@router.get("/dashboard")
def dashboard(days: int = Query(30, ge=1, le=180), s: Session = Depends(get_db)):
    window = Window(m.utcnow(), days)
    traces, steps, sessions = _load(s, window)
    out = compute_usage(traces=traces, steps=steps, sessions=sessions, window=window)

    hubs = {h.id: h for h in HubRepo(s).list()}
    current = ScoreRepo(s).latest_for_all_hubs("current", "composite")
    bands = Counter(sc.band for sc in current.values())
    out["risk_bands"] = [{"band": b, "hubs": bands.get(b, 0)} for b in BANDS]
    out["hubs_scored"] = len(current)
    out["hubs_total"] = len(hubs)
    out["top_risk_hubs"] = [
        {"hub": hubs[hid].name, "state": hubs[hid].state, "score": round(sc.score, 1), "band": sc.band}
        for hid, sc in sorted(current.items(), key=lambda kv: -kv[1].score)[:5] if hid in hubs]
    out["alerts"] = [{"id": a.id, "hub_name": getattr(hubs.get(a.hub_id), "name", None), "hazard": a.hazard,
                      "old_score": a.old_score, "new_score": a.new_score, "delta": a.delta,
                      "created_at": a.created_at.isoformat(), "delivered": a.delivered}
                     for a in AlertRepo(s).recent(8)]
    return out


@router.get("/finops")
def finops(request: Request, days: int = Query(30, ge=1, le=180), s: Session = Depends(get_db)):
    window = Window(m.utcnow(), days)
    traces, steps, sessions = _load(s, window)
    now = window.now
    cache = [(src, utc(exp) > now) for src, exp in s.execute(select(m.ApiCache.source, m.ApiCache.expires_at))]
    return compute_finops(traces=traces, steps=steps, sessions=sessions,
                          pricing=load_pricing(request.app.state.settings.model_pricing_json),
                          primary_model=_primary_model(request), window=window, cache_sources=cache)


# ---------------- Evals ----------------
class StartEvalRequest(BaseModel):
    case_ids: list[str] | None = None


def _run_out(r: m.EvalRun) -> dict:
    return {"id": r.id, "started_at": iso(r.started_at), "finished_at": iso(r.finished_at), "status": r.status,
            "triggered_by": r.triggered_by, "model": r.model, "total": r.total, "completed": r.completed,
            "passed": r.passed, "score": r.score, "cost_usd": round(r.cost_usd, 6),
            "avg_latency_ms": r.avg_latency_ms, "error": r.error}


def _eval_busy(request: Request) -> bool:
    task = getattr(request.app.state, "eval_task", None)
    return task is not None and not task.done()


@router.get("/evals/cases")
def eval_cases(s: Session = Depends(get_db)):
    cases = load_cases()
    last = s.scalar(select(m.EvalRun).where(m.EvalRun.status == "completed", m.EvalRun.completed > 0)
                    .order_by(m.EvalRun.started_at.desc()).limit(1))
    per_case = (last.cost_usd / last.completed) if last else None
    return {"cases": [{"id": c.id, "category": c.category, "question": c.question, "setup": c.setup,
                       "checks": list(c.expect)} for c in cases],
            "estimated_cost_per_case": per_case}


@router.get("/evals")
def eval_runs(request: Request, limit: int = Query(20, ge=1, le=100), s: Session = Depends(get_db)):
    runs = s.scalars(select(m.EvalRun).order_by(m.EvalRun.started_at.desc()).limit(limit))
    return {"running": _eval_busy(request), "runs": [_run_out(r) for r in runs]}


@router.get("/evals/{run_id}")
def eval_run(run_id: str, s: Session = Depends(get_db)):
    run = s.get(m.EvalRun, run_id)
    if run is None:
        raise ApiError(404, "eval_run_not_found", f"Eval run {run_id} not found")
    rows = s.scalars(select(m.EvalResult).where(m.EvalResult.run_id == run_id).order_by(m.EvalResult.id))
    return {**_run_out(run), "results": [
        {"id": r.id, "case_id": r.case_id, "category": r.category, "question": r.question, "passed": r.passed,
         "score": r.score, "checks": r.checks, "intent": r.intent, "tools": r.tools, "answer": r.answer,
         "latency_ms": r.latency_ms, "cost_usd": round(r.cost_usd, 6), "trace_id": r.trace_id,
         "error": r.error} for r in rows]}


@router.post("/evals", status_code=202)
async def start_eval(request: Request, body: StartEvalRequest | None = None,
                     user: User = Depends(require_admin), s: Session = Depends(get_db)):
    st = request.app.state
    if st.llm is None:
        raise ApiError(503, "llm_unavailable", "No LLM provider is configured; evals need one.")
    if _eval_busy(request):
        raise ApiError(409, "eval_running", "An eval run is already in progress.")
    cases = select_cases(body.case_ids if body else None)
    if not cases:
        raise ApiError(422, "no_cases", "No eval cases matched.")
    run_id = create_run(st, user.username, cases)
    st.eval_task = asyncio.create_task(execute_run(st, run_id, cases))
    return _run_out(s.get(m.EvalRun, run_id))


@router.post("/evals/{run_id}/cancel")
def cancel_eval(run_id: str, request: Request, s: Session = Depends(get_db)):
    run = s.get(m.EvalRun, run_id)
    if run is None:
        raise ApiError(404, "eval_run_not_found", f"Eval run {run_id} not found")
    if run.status == "running" and _eval_busy(request):
        request.app.state.eval_task.cancel()
    return {"id": run_id, "status": "cancelling" if run.status == "running" else run.status}
