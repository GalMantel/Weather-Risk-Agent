"""Agent loop: load history -> plan -> tool calls -> final structured answer -> persist."""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import dataclass

from app.agent import schemas as S
from app.agent.llm.router import LLMRouter, LLMUnavailable
from app.agent.prompts import ANSWER_PROMPT, plan_prompt
from app.agent.tools import execute_tool
from app.db.repositories import MessageRepo, SessionRepo, TraceRepo
from app.scoring.service import ScoreContext

HISTORY_N = 10
MAX_TOOL_CALLS = 8
CONTEXT_TURNS = 2     # recent assistant turns whose tool results are replayed
CONTEXT_CHARS = 700   # cap per tool summary
CONF_ORDER = {"low": 0, "medium": 1, "high": 2}


@dataclass
class AgentResult:
    response: S.AgentResponse
    trace_id: str
    provider_used: str | None
    error: str | None = None


def reconcile(resp: S.AgentResponse, results: list[S.ToolResult]) -> S.AgentResponse:
    """Code is authoritative: overwrite ranking numbers from tool output, drop unbacked
    rows, replace evidence with tool evidence, cap confidence by data coverage."""
    truth = {(s.hub, s.hazard): s for r in results if r.ok for s in r.scores}
    ranking = []
    for row in resp.ranking:
        t = truth.get((row.hub, row.hazard))
        if t:
            ranking.append(S.RankedHub(hub=t.hub, hazard=t.hazard, score=t.score, band=t.band))
    resp.ranking = ranking
    resp.evidence = [e for r in results if r.ok for e in r.evidence]
    limits = list(resp.limitations)
    conf = resp.confidence
    for r in results:
        if not r.ok:
            limits.append(f"Tool {r.tool} failed: {r.error}")
            conf = "low"
            continue
        c = r.data_coverage
        floor = "low" if c.get("missing") else "medium" if c.get("stale") or c.get("proxies") else "high"
        if c.get("missing"):
            limits.append(f"Missing inputs ({r.tool}): {', '.join(c['missing'])}")
        if c.get("stale"):
            limits.append(f"Stale cached data ({r.tool}): {', '.join(c['stale'])}")
        if CONF_ORDER[floor] < CONF_ORDER[conf]:
            conf = floor
    resp.confidence = conf
    resp.limitations = list(dict.fromkeys(limits))
    return resp


def tool_context(calls: list[S.ToolCall], results: list[S.ToolResult]) -> list[dict]:
    """Compact, durable record of what tools returned this turn (stored with the assistant
    message so later turns can reuse it instead of re-deriving numbers from prose)."""
    out = []
    for call, r in zip(calls, results):
        if not r.ok:
            continue
        if r.scores:
            summary = "; ".join(f"{x.hub}/{x.hazard}/{x.kind}={x.score:.1f} ({x.band})" for x in r.scores)
            if r.tool == "explain_score":
                summary += " components=" + json.dumps(r.scores[0].components, default=str)
        else:
            summary = json.dumps(r.data, default=str)
        out.append({"tool": r.tool, "args": call.args.model_dump(), "summary": summary[:CONTEXT_CHARS]})
    return out


def _with_tool_context(content: str, ctx_items: list[dict]) -> str:
    lines = [f"- {c['tool']}({json.dumps(c['args'], default=str)}): {c['summary']}" for c in ctx_items]
    return f"{content}\n\n[Tool results from this earlier turn; 'current' data may be outdated]\n" + "\n".join(lines)


def _history_messages(session, session_id: str) -> list[dict]:
    msgs = MessageRepo(session).last_n(session_id, HISTORY_N)
    # Only the most recent assistant turns carry tool results, to bound prompt size.
    carry = {m.id for m in [m for m in msgs if m.role == "assistant"][-CONTEXT_TURNS:]}
    out = []
    for m in msgs:
        content = m.content
        items = (m.structured_json or {}).get("tool_context") if m.id in carry else None
        if items:
            content = _with_tool_context(content, items)
        out.append({"role": m.role, "content": content})
    return out


async def run_agent(session_id: str, message: str, ctx: ScoreContext, llm: LLMRouter | None,
                    trace_id: str | None = None) -> AgentResult:
    s = ctx.session
    trace_id = trace_id or str(uuid.uuid4())
    traces = TraceRepo(s)
    traces.start(trace_id, session_id)
    t0 = time.perf_counter()
    if SessionRepo(s).get(session_id) is None:
        SessionRepo(s).create(title=message[:60], session_id=session_id)
    history = _history_messages(s, session_id)
    MessageRepo(s).add(session_id, "user", message, trace_id=trace_id)
    providers: list[str] = []

    def log_attempt(step: str):
        def _cb(a: dict):
            who = f"{a['provider']}:{a['model']}" if a.get("provider") and a.get("model") else a.get("provider")
            if a.get("provider") and not a.get("error"):
                providers.append(who)
            traces.add_step(trace_id, "error" if a.get("error") else "llm", step,
                            provider=who, input={"attempt": a.get("attempt")},
                            latency_ms=a.get("latency_ms"), tokens_in=a.get("tokens_in"),
                            tokens_out=a.get("tokens_out"), error=a.get("error"))
        return _cb

    def fail(msg: str) -> AgentResult:
        resp = S.AgentResponse(intent="error", answer=msg, confidence="low",
                               limitations=["The AI service was unavailable; no analysis was produced."])
        MessageRepo(s).add(session_id, "assistant", resp.answer, resp.model_dump(), trace_id)
        traces.finish(trace_id, int((time.perf_counter() - t0) * 1000), "error")
        return AgentResult(resp, trace_id, None, msg)

    if llm is None:
        return fail("No LLM provider is configured. Set ANTHROPIC_API_KEY and/or OPENAI_API_KEY.")
    try:
        plan_res = await llm.complete(
            [{"role": "system", "content": plan_prompt()}, *history,
             {"role": "user", "content": message}], S.AgentPlan, on_attempt=log_attempt("plan"))
        plan: S.AgentPlan = plan_res.parsed  # type: ignore[assignment]

        calls = plan.tool_calls[:MAX_TOOL_CALLS]

        async def timed(call: S.ToolCall) -> tuple[S.ToolResult, int]:
            ts = time.perf_counter()
            r = await execute_tool(ctx, call.name, call.args.model_dump())
            return r, int((time.perf_counter() - ts) * 1000)

        # Tools are independent: run concurrently. DB access is synchronous (never yields),
        # so sharing the session across tasks is safe; only the HTTP awaits interleave.
        timed_results = await asyncio.gather(*(timed(c) for c in calls))
        results: list[S.ToolResult] = []
        for call, (r, ms) in zip(calls, timed_results):  # trace written in plan order
            results.append(r)
            traces.add_step(trace_id, "tool" if r.ok else "error", call.name, input=call.args.model_dump(),
                            output=r.model_dump(mode="json"), latency_ms=ms, error=r.error)

        payload = json.dumps({"plan_intent": plan.intent,
                              "tool_results": [r.model_dump(mode="json", exclude={"evidence"})
                                               for r in results]}, default=str)
        ans_res = await llm.complete(
            [{"role": "system", "content": ANSWER_PROMPT}, *history,
             {"role": "user", "content": f"Question: {message}\n\nTool results:\n{payload}"}],
            S.AgentResponse, on_attempt=log_attempt("answer"))
        resp = reconcile(ans_res.parsed, results)  # type: ignore[arg-type]
    except LLMUnavailable as e:
        return fail(f"Sorry, I couldn't reach the AI service right now. ({e})")

    MessageRepo(s).add(session_id, "assistant", resp.answer,
                       {**resp.model_dump(), "tool_context": tool_context(calls, results)}, trace_id)
    traces.finish(trace_id, int((time.perf_counter() - t0) * 1000), "ok")
    return AgentResult(resp, trace_id, providers[-1] if providers else None)
