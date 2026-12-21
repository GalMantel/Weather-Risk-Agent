import time

from app.evals.grading import Observed, grade, load_cases, summarize
from tests.test_api import make_client


def obs(**kw):
    base = dict(intent="rank", answer="Miami Hub leads with 81.2.", ranking_hubs=["miami", "kansas-city"],
                tools=["rank_hubs"], assumptions=["a"], limitations=[], latency_ms=1200)
    return Observed(**{**base, **kw})


def test_cases_file_is_valid_and_uses_known_checks():
    cases = load_cases()
    assert len(cases) >= 8 and len({c.id for c in cases}) == len(cases)
    for c in cases:
        assert all(ch["detail"] != f"unknown expectation '{ch['name']}'" for ch in grade(c.expect, obs())), c.id


def test_grade_checks():
    checks = grade({"intent": ["rank"], "tools_any": ["rank_hubs", "x"], "ranking_top1_in": ["Miami Hub"],
                    "ranking_include": ["kansas city"], "ranking_exclude": ["denver"], "mentions_all": ["miami"],
                    "has_limitations": True, "has_number": True, "max_latency_ms": 2000, "ranking_min": 2}, obs())
    assert all(c["passed"] for c in checks), checks
    assert summarize(checks) == (True, 1.0)
    bad = grade({"intent": ["compare"], "tools_all": ["compare_hubs"], "ranking_max": 0}, obs())
    assert [c["passed"] for c in bad] == [False, False, False]
    assert summarize(bad + checks[:1]) == (False, 0.25)


def test_admin_can_run_evals_end_to_end():
    with make_client(login="admin") as c:
        cases = c.get("/api/admin/evals/cases").json()["cases"]
        run = c.post("/api/admin/evals", json={"case_ids": [cases[0]["id"], cases[1]["id"]]})
        assert run.status_code == 202 and run.json()["total"] == 2
        rid = run.json()["id"]
        for _ in range(100):
            detail = c.get(f"/api/admin/evals/{rid}").json()
            if detail["status"] != "running":
                break
            time.sleep(0.05)
        assert detail["status"] == "completed" and detail["completed"] == 2
        assert len(detail["results"]) == 2 and detail["results"][0]["checks"]
        runs = c.get("/api/admin/evals").json()
        assert runs["running"] is False and runs["runs"][0]["id"] == rid
        assert c.post("/api/admin/evals", json={"case_ids": ["nope"]}).status_code == 422
    with make_client(login="admin", llm=None) as c:
        assert c.post("/api/admin/evals").status_code == 503
