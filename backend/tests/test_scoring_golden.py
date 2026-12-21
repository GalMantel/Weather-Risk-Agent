"""Offline golden checks: real FEMA NRI snapshot + seeded hubs, no LLM, no network.

Open-Meteo history is not available offline, so exposure is computed from the NRI components
only (the engine renormalises over the components that are present). Only orderings that follow
from NRI frequencies alone are asserted; the history-driven part is covered in test_scoring.py.
"""
import pytest

from app.data.fema_nri import nri_for_county
from app.db.seed import HUBS
from app.scoring import engine

REGION = {h[0]: h[6] for h in HUBS}


@pytest.fixture(scope="module")
def scores():
    return {h[0]: engine.compute_exposure(None, nri_for_county(h[7]), h[8]) for h in HUBS}


def ranked(scores, hazard, hubs=None):
    pool = [s for s in scores if hubs is None or s in hubs]
    return sorted(pool, key=lambda s: scores[s][hazard]["score"], reverse=True)


def test_every_hub_has_nri_data_and_all_hazards(scores):
    assert len(scores) == 12
    for s in scores.values():
        assert set(s) >= {"winter", "hurricane", "flood", "heat", "severe_storm", "composite"}
        assert all(0 <= v["score"] <= 100 for v in s.values())


def test_hurricane_order_gulf_and_east_coast(scores):
    order = ranked(scores, "hurricane")
    assert order[:3] == ["miami", "houston", "new-york"]
    assert scores["denver"]["hurricane"]["score"] < 10 and scores["minneapolis"]["hurricane"]["score"] < 10


def test_miami_vs_houston_flood_and_hurricane(scores):
    assert scores["miami"]["hurricane"]["score"] > scores["houston"]["hurricane"]["score"]
    assert scores["houston"]["flood"]["score"] > scores["miami"]["flood"]["score"]


def test_heat_leaders_are_sunbelt(scores):
    assert set(ranked(scores, "heat")[:2]) == {"dallas", "phoenix"}


def test_midwest_winter_exceeds_hot_southern_hubs(scores):
    midwest = [s for s, r in REGION.items() if r == "Midwest"]
    assert sorted(midwest) == ["chicago", "detroit", "kansas-city", "minneapolis"]
    floor = min(scores[s]["winter"]["score"] for s in midwest)
    assert all(scores[s]["winter"]["score"] < floor for s in ("miami", "houston", "phoenix", "dallas"))


def test_scores_are_independent_of_hub_set(scores):
    solo = engine.compute_exposure(None, nri_for_county("12086"), True)
    assert solo["hurricane"]["score"] == scores["miami"]["hurricane"]["score"]


def test_explain_components_for_dallas_are_traceable(scores):
    comps = scores["dallas"]["composite"]["components"]
    assert set(comps) == {"winter", "hurricane", "flood", "heat", "severe_storm"}
    assert abs(sum(c["weight"] for c in comps.values()) - 1.0) < 1e-9
    heat = scores["dallas"]["heat"]["components"]
    assert any(c.get("status") == "used" for c in heat.values())
