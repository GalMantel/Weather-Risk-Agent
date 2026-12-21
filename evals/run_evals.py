"""Run the eval set from the command line (`make eval`). Real LLM calls: this costs money.

Cases live in backend/app/evals/cases.yaml (shipped with the backend so the admin UI can run
them too). Results are stored in the configured DATABASE_URL and show up in Admin -> Evals.

    python evals/run_evals.py                 # all cases
    python evals/run_evals.py top3-exposure   # selected case ids
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import httpx  # noqa: E402

from app.agent.llm.router import build_router  # noqa: E402
from app.agent.orchestrator import run_agent  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import models as m  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.seed import seed_hubs  # noqa: E402
from app.db.session import ensure_sqlite_columns, make_engine, make_session_factory  # noqa: E402
from app.evals.runner import create_run, execute_run, select_cases  # noqa: E402


async def main(case_ids: list[str]) -> int:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    if str(engine.url).startswith("sqlite"):
        Base.metadata.create_all(engine)
        ensure_sqlite_columns(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        seed_hubs(s)
    llm = build_router(settings)
    if llm is None:
        print("No LLM configured (set ANTHROPIC_API_KEY and/or OPENAI_API_KEY).")
        return 2
    cases = select_cases(case_ids or None)
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as http:
        state = SimpleNamespace(session_factory=factory, settings=settings, http=http, llm=llm,
                                run_agent=run_agent)
        run_id = create_run(state, "cli", cases)
        print(f"Eval run {run_id}: {len(cases)} cases")
        await execute_run(state, run_id, cases)
    with factory() as s:
        run = s.get(m.EvalRun, run_id)
        for r in s.query(m.EvalResult).filter_by(run_id=run_id).order_by(m.EvalResult.id):
            mark = "PASS" if r.passed else "FAIL"
            print(f"  {mark}  {r.case_id:<28} {r.score:>5.0%}  {r.latency_ms or 0:>6} ms  ${r.cost_usd:.4f}")
            for c in r.checks:
                if not c["passed"]:
                    print(f"          - {c['name']}: {c['detail']}")
            if r.error:
                print(f"          ! {r.error}")
        print(f"{run.passed}/{run.total} passed, score {run.score or 0:.0%}, cost ${run.cost_usd:.4f} ({run.status})")
        return 0 if run.status == "completed" and run.passed == run.total else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
