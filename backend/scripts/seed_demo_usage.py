"""Seed ~45 days of realistic demo activity so the admin Dashboard, FinOps and Evals pages
(and the hub history charts) look populated in a fresh install.

Adds: chat sessions/messages/traces/LLM+tool steps (Sonnet primary, some Haiku/OpenAI fallbacks,
a few failures), daily composite current-risk history per hub, a few alerts, and past eval runs.
All rows use deterministic ids / markers, so re-running is idempotent and --clear removes exactly
what was seeded (never your real data).

    python scripts/seed_demo_usage.py           # seed (replaces any previous seed)
    python scripts/seed_demo_usage.py --clear   # remove seeded rows only
"""
from __future__ import annotations

import argparse
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import models as m  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.seed import seed_hubs  # noqa: E402
from app.db.session import ensure_sqlite_columns, make_engine, make_session_factory  # noqa: E402
from app.evals.grading import load_cases  # noqa: E402
from app.scoring.normalise import band  # noqa: E402

NS = uuid.UUID("6f1c2a52-8d0e-4b8e-9a51-6a3f0c1d2e7b")
MARK = "demo-seed"
DAYS = 45
SONNET = "anthropic:claude-sonnet-5-5"
HAIKU = "anthropic:claude-haiku-5-5"
GPT = "openai:gpt-4o"
USERS = [("analyst", 0.42), ("admin", 0.12), ("j.rivera", 0.18), ("m.chen", 0.16), ("s.patel", 0.12)]
QUESTIONS = [
    ("rank", "Which 3 hubs have the highest overall weather exposure?", ["rank_hubs"]),
    ("compare", "Compare Miami and Houston for hurricane and flood risk.", ["compare_hubs"]),
    ("rank", "Which Midwest hub has the most winter risk?", ["list_hubs", "rank_hubs"]),
    ("explain", "Why does Chicago score high for winter risk?", ["explain_score"]),
    ("rank", "Where is heat exposure highest?", ["rank_hubs"]),
    ("stat", "How many hot days did Phoenix have last year?", ["get_climate_stats"]),
    ("rank", "What is the current 7-day risk across all hubs?", ["get_current_risk", "rank_hubs"]),
    ("compare", "Compare Denver and Minneapolis for winter disruption.", ["compare_hubs"]),
    ("history", "How has Houston's current risk changed this month?", ["get_score_history"]),
    ("rank", "Which hubs face the biggest severe storm exposure?", ["rank_hubs"]),
    ("explain", "Explain New York's flood score.", ["explain_score"]),
    ("stat", "How many heavy rain days did Atlanta have last year?", ["get_climate_stats"]),
]
TOOL_LAT = {"rank_hubs": (40, 400), "compare_hubs": (60, 500), "list_hubs": (5, 30), "explain_score": (30, 250),
            "get_climate_stats": (300, 1800), "get_current_risk": (400, 2500), "get_score_history": (10, 80)}
HUB_BASE = {"miami": 62, "houston": 58, "new-york": 41, "chicago": 44, "minneapolis": 47, "detroit": 39,
            "kansas-city": 36, "dallas": 35, "atlanta": 30, "denver": 33, "phoenix": 38, "seattle": 22}


def uid(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(map(str, parts))))


def clear(s) -> dict[str, int]:
    sessions = list(s.scalars(select(m.ChatSession.id).where(m.ChatSession.title.like(f"%\u200b"))))
    traces = list(s.scalars(select(m.Trace.trace_id).where(m.Trace.session_id.in_(sessions)))) if sessions else []
    runs = list(s.scalars(select(m.EvalRun.id).where(m.EvalRun.triggered_by.like(f"%{MARK}%"))))
    n = {}
    if traces:
        n["trace_steps"] = s.execute(delete(m.TraceStep).where(m.TraceStep.trace_id.in_(traces))).rowcount
        n["traces"] = s.execute(delete(m.Trace).where(m.Trace.trace_id.in_(traces))).rowcount
    if sessions:
        n["messages"] = s.execute(delete(m.Message).where(m.Message.session_id.in_(sessions))).rowcount
        n["sessions"] = s.execute(delete(m.ChatSession).where(m.ChatSession.id.in_(sessions))).rowcount
    if runs:
        n["eval_results"] = s.execute(delete(m.EvalResult).where(m.EvalResult.run_id.in_(runs))).rowcount
        n["eval_runs"] = s.execute(delete(m.EvalRun).where(m.EvalRun.id.in_(runs))).rowcount
    n["risk_scores"] = s.execute(delete(m.RiskScore).where(m.RiskScore.data_version == MARK)).rowcount
    n["alerts"] = s.execute(delete(m.Alert).where(m.Alert.delivery_info == MARK)).rowcount
    s.commit()
    return n


def llm_attempts(rng: random.Random) -> list[tuple[str, bool]]:
    """Provider chain outcome for one LLM call: [(label, ok), ...]."""
    r = rng.random()
    if r < 0.945:
        return [(SONNET, True)]
    if r < 0.985:
        return [(SONNET, False), (SONNET, False), (HAIKU, True)]
    if r < 0.996:
        return [(SONNET, False), (HAIKU, False), (GPT, True)]
    return [(SONNET, False), (HAIKU, False), (GPT, False)]


def seed_usage(s, rng: random.Random, now: datetime, hubs: list[m.Hub]) -> int:
    slugs = [h.slug for h in hubs]
    names = {h.slug: h.name for h in hubs}
    n_traces = 0
    session_no = 0
    for d in range(DAYS, -1, -1):
        day = (now - timedelta(days=d)).replace(hour=0, minute=0, second=0, microsecond=0)
        weekday = day.weekday() < 5
        growth = 1 + (DAYS - d) / DAYS * 0.6           # adoption grows over the period
        n_sessions = int(rng.randint(9, 15) * growth) if weekday else rng.randint(1, 4)
        for _ in range(n_sessions):
            session_no += 1
            user = rng.choices([u for u, _ in USERS], [w for _, w in USERS])[0]
            start = day + timedelta(hours=rng.choices(range(24), [1, 1, 1, 1, 1, 1, 2, 4, 8, 10, 10, 9, 7, 8,
                                                                  9, 9, 8, 6, 4, 3, 2, 2, 1, 1])[0],
                                    minutes=rng.randint(0, 59))
            if start > now:
                continue
            sid = uid("session", session_no)
            kind, q0, _ = rng.choice(QUESTIONS)
            # Zero-width space suffix marks seeded sessions without showing up in the UI.
            s.add(m.ChatSession(id=sid, title=q0[:60] + "\u200b", created_at=start, username=user))
            t = start
            for turn in range(rng.choice([1, 1, 1, 2, 2, 3])):
                intent, q, tools = QUESTIONS[rng.randrange(len(QUESTIONS))] if turn else (kind, q0, _tools(q0))
                tid = uid("trace", session_no, turn)
                n_traces += 1
                seq = 0
                steps = []

                def add(type_, name, provider=None, lat=None, tin=None, tout=None, err=None, at=None, **io):
                    nonlocal seq
                    seq += 1
                    steps.append(m.TraceStep(trace_id=tid, seq=seq, type=type_, name=name, provider=provider,
                                             latency_ms=lat, tokens_in=tin, tokens_out=tout, error=err,
                                             created_at=at, input=io.get("input"), output=io.get("output")))

                clock = t
                failed = False
                for stage in ("plan", "answer"):
                    for label, ok in llm_attempts(rng):
                        clock += timedelta(milliseconds=rng.randint(300, 900))
                        if ok:
                            slow = 1.0 if label != GPT else 1.3
                            lat = int((rng.randint(1400, 3800) if stage == "plan" else rng.randint(2600, 7800)) * slow)
                            tin = rng.randint(2400, 4200) if stage == "plan" else rng.randint(3200, 8200)
                            tout = rng.randint(120, 420) if stage == "plan" else rng.randint(380, 1100)
                            add("llm", stage, label, lat, tin, tout, at=clock, input={"attempt": 1})
                            clock += timedelta(milliseconds=lat)
                        else:
                            lat = rng.randint(800, 9000)
                            err = rng.choice(["overloaded (529)", "timeout after 45s", "rate_limited (429)",
                                              "invalid JSON in response"])
                            add("error", stage, label, lat, err=err, at=clock, input={"attempt": 1})
                            clock += timedelta(milliseconds=lat)
                    if steps[-1].type == "error":
                        failed = True
                        break
                    if stage == "plan":
                        for tool in tools:
                            lo, hi = TOOL_LAT.get(tool, (20, 300))
                            lat = rng.randint(lo, hi)
                            bad = rng.random() < 0.025
                            add("error" if bad else "tool", tool, None, lat, at=clock,
                                err="upstream data source unavailable" if bad else None,
                                input={"seeded": True}, output={"ok": not bad})
                        clock += timedelta(milliseconds=max(st.latency_ms or 0 for st in steps[-len(tools):]))
                dur = int((clock - t).total_seconds() * 1000)
                s.add(m.Trace(trace_id=tid, session_id=sid, started_at=t, duration_ms=dur,
                              status="error" if failed else "ok"))
                s.add_all(steps)
                s.add(m.Message(session_id=sid, role="user", content=q, trace_id=tid, created_at=t))
                resp = _response(rng, intent, slugs, names, failed)
                s.add(m.Message(session_id=sid, role="assistant", content=resp["answer"], structured_json=resp,
                                trace_id=tid, created_at=clock))
                t = clock + timedelta(seconds=rng.randint(30, 600))
    return n_traces


def _tools(q: str) -> list[str]:
    return next(tools for _, qq, tools in QUESTIONS if qq == q)


def _response(rng, intent, slugs, names, failed) -> dict:
    if failed:
        return {"intent": "error", "answer": "Sorry, I couldn't reach the AI service right now.", "ranking": [],
                "evidence": [], "confidence": "low", "assumptions": [],
                "limitations": ["The AI service was unavailable; no analysis was produced."], "follow_ups": []}
    picks = sorted(rng.sample(slugs, 3), key=lambda x: -HUB_BASE.get(x, 30))
    hazard = rng.choice(["composite", "winter", "hurricane", "flood", "heat", "severe_storm"])
    ranking = []
    for i, h in enumerate(picks):
        sc = round(max(5.0, min(95.0, HUB_BASE.get(h, 30) + rng.uniform(-8, 12) - i * 3)), 1)
        ranking.append({"hub": h, "hazard": hazard, "score": sc, "band": band(sc)})
    ranking.sort(key=lambda r: -r["score"])
    lead = names[ranking[0]["hub"]]
    return {"intent": intent,
            "answer": f"{lead} has the highest {hazard.replace('_', ' ')} score ({ranking[0]['score']}), "
                      f"followed by {names[ranking[1]['hub']]} and {names[ranking[2]['hub']]}. "
                      "Scores are fixed-threshold indices from FEMA NRI and Open-Meteo data.",
            "ranking": ranking if intent in ("rank", "compare") else [], "evidence": [],
            "confidence": rng.choice(["high", "high", "medium"]),
            "assumptions": ["Hub location is a single point at the city centre."],
            "limitations": ["Scores are indices, not probabilities."], "follow_ups": []}


def seed_scores(s, rng: random.Random, now: datetime, hubs: list[m.Hub]) -> int:
    """Daily composite current-risk history per hub (the hub drawer's 30-day chart)."""
    n = 0
    for h in hubs:
        level = HUB_BASE.get(h.slug, 30) * 0.7
        for d in range(DAYS, 0, -1):
            level = max(3.0, min(92.0, level + rng.gauss(0, 4.5) + (HUB_BASE.get(h.slug, 30) * 0.7 - level) * 0.15))
            if rng.random() < 0.04:
                level = min(92.0, level + rng.uniform(15, 30))   # occasional storm spike
            at = (now - timedelta(days=d)).replace(hour=6, minute=0, second=0, microsecond=0)
            s.add(m.RiskScore(hub_id=h.id, kind="current", hazard="composite", score=round(level, 1),
                              band=band(level), components={}, data_coverage={}, data_version=MARK,
                              computed_at=at))
            n += 1
    return n


def seed_alerts(s, rng: random.Random, now: datetime, hubs: list[m.Hub]) -> int:
    pool = [("miami", "hurricane"), ("houston", "flood"), ("minneapolis", "winter"), ("chicago", "winter"),
            ("phoenix", "heat"), ("kansas-city", "severe_storm"), ("dallas", "severe_storm"), ("new-york", "flood")]
    by_slug = {h.slug: h for h in hubs}
    n = 0
    for i, (slug, hz) in enumerate(pool):
        if slug not in by_slug:
            continue
        old = round(rng.uniform(15, 45), 1)
        new = round(old + rng.choice([1, 1, -1]) * rng.uniform(5.5, 22), 1)
        s.add(m.Alert(hub_id=by_slug[slug].id, hazard=hz, old_score=old, new_score=new, delta=round(new - old, 1),
                      created_at=now - timedelta(days=i * 3 + rng.randint(0, 2), hours=rng.randint(0, 12)),
                      delivered=rng.random() < 0.8, delivery_info=MARK))
        n += 1
    return n


def seed_evals(s, rng: random.Random, now: datetime) -> int:
    cases = load_cases()
    days_ago = [28, 24, 20, 16, 12, 9, 6, 3, 1]
    for i, d in enumerate(days_ago):
        quality = 0.55 + i * 0.035                    # prompt tuning improves pass rate over time
        rid = uid("eval", i)
        start = (now - timedelta(days=d)).replace(hour=rng.randint(9, 17), minute=rng.randint(0, 59))
        model = "claude-sonnet-5-5"
        run = m.EvalRun(id=rid, started_at=start, status="completed", model=model, total=len(cases),
                        triggered_by=f"{rng.choice(['admin', 'admin', 'cli'])} ({MARK})")
        s.add(run)
        clock, scores, lats, passed, cost = start, [], [], 0, 0.0
        for c in cases:
            checks = []
            for key in c.expect:
                ok = rng.random() < min(0.97, quality + 0.08)
                checks.append({"name": key, "passed": ok, "detail": "ok" if ok else f"{key} not satisfied"})
            n_ok = sum(ch["passed"] for ch in checks)
            score = n_ok / len(checks) if checks else 1.0
            lat = rng.randint(4200, 14000)
            cc = rng.uniform(0.018, 0.045) * (1 + len(c.setup))
            clock += timedelta(milliseconds=lat)
            s.add(m.EvalResult(run_id=rid, case_id=c.id, category=c.category, question=c.question,
                               passed=n_ok == len(checks), score=score, checks=checks,
                               intent=c.expect.get("intent", ["rank"])[0], tools=list(c.expect.get("tools_any", []))[:1],
                               answer="(seeded demo result)", latency_ms=lat, cost_usd=cc, created_at=clock))
            scores.append(score)
            lats.append(lat)
            passed += n_ok == len(checks)
            cost += cc
        run.completed, run.passed, run.cost_usd = len(cases), passed, cost
        run.score, run.avg_latency_ms, run.finished_at = sum(scores) / len(scores), int(sum(lats) / len(lats)), clock
    return len(days_ago)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clear", action="store_true", help="remove seeded rows and exit")
    ap.add_argument("--seed", type=int, default=7, help="random seed")
    args = ap.parse_args()

    settings = get_settings()
    engine = make_engine(settings.database_url)
    if str(engine.url).startswith("sqlite"):
        Base.metadata.create_all(engine)
        ensure_sqlite_columns(engine)
    with make_session_factory(engine)() as s:
        seed_hubs(s)
        removed = clear(s)
        if args.clear:
            print("Removed seeded rows:", {k: v for k, v in removed.items() if v})
            return
        rng = random.Random(args.seed)
        now = datetime.now(timezone.utc)
        hubs = list(s.scalars(select(m.Hub)))
        n_tr = seed_usage(s, rng, now, hubs)
        n_sc = seed_scores(s, rng, now, hubs)
        n_al = seed_alerts(s, rng, now, hubs)
        n_ev = seed_evals(s, rng, now)
        s.commit()
        print(f"Seeded {n_tr} chat traces, {n_sc} score points, {n_al} alerts, {n_ev} eval runs "
              f"({settings.database_url}). Remove with --clear.")


if __name__ == "__main__":
    main()
