"""Deterministic graders. Pure functions: (case expectations, observed run) -> checks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CASES_FILE = Path(__file__).with_name("cases.yaml")


@dataclass(frozen=True)
class EvalCase:
    id: str
    question: str
    category: str = ""
    setup: list[str] = field(default_factory=list)
    expect: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Observed:
    intent: str | None
    answer: str
    ranking_hubs: list[str]
    tools: list[str]
    assumptions: list[str]
    limitations: list[str]
    latency_ms: int | None


def load_cases(path: Path = CASES_FILE) -> list[EvalCase]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return [EvalCase(id=c["id"], question=c["question"], category=c.get("category", ""),
                     setup=list(c.get("setup", [])), expect=dict(c.get("expect", {}))) for c in raw]


def norm(s: str) -> str:
    return re.sub(r"[\s_-]+", " ", s.lower()).replace(" hub", "").strip()


def _has(hubs: list[str], want: str) -> bool:
    w = norm(want)
    return any(w == h or w in h for h in hubs)


def grade(expect: dict[str, Any], o: Observed) -> list[dict]:
    """One check per expectation key: {name, passed, detail}."""
    hubs = [norm(h) for h in o.ranking_hubs]
    text = o.answer.lower()
    tools = set(o.tools)
    out: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        out.append({"name": name, "passed": bool(ok), "detail": detail})

    for key, val in expect.items():
        if key == "intent":
            check(key, o.intent in val, f"got '{o.intent}', want one of {val}")
        elif key == "tools_any":
            check(key, bool(tools & set(val)), f"called {sorted(tools) or 'none'}, want any of {val}")
        elif key == "tools_all":
            missing = sorted(set(val) - tools)
            check(key, not missing, f"missing {missing}" if missing else "all called")
        elif key == "no_tools":
            check(key, not tools if val else True, f"called {sorted(tools) or 'none'}")
        elif key == "ranking_min":
            check(key, len(hubs) >= val, f"{len(hubs)} ranked rows, want >= {val}")
        elif key == "ranking_max":
            check(key, len(hubs) <= val, f"{len(hubs)} ranked rows, want <= {val}")
        elif key == "ranking_include":
            missing = [h for h in val if not _has(hubs, h)]
            check(key, not missing, f"missing {missing}" if missing else "all present")
        elif key == "ranking_exclude":
            present = [h for h in val if _has(hubs, h)]
            check(key, not present, f"unexpected {present}" if present else "none present")
        elif key == "ranking_top1_in":
            top = hubs[0] if hubs else None
            check(key, top is not None and any(norm(v) == top or norm(v) in top for v in val),
                  f"top is '{top}', want one of {val}")
        elif key == "mentions_any":
            hit = [v for v in val if v.lower() in text]
            check(key, bool(hit), f"found {hit}" if hit else f"none of {val} in answer")
        elif key == "mentions_all":
            miss = [v for v in val if v.lower() not in text]
            check(key, not miss, f"missing {miss}" if miss else "all mentioned")
        elif key == "has_limitations":
            n = len(o.assumptions) + len(o.limitations)
            check(key, n > 0 if val else True, f"{n} assumptions/limitations")
        elif key == "has_number":
            check(key, bool(re.search(r"\d", o.answer)) if val else True, "answer contains a number"
                  if re.search(r"\d", o.answer) else "no number in answer")
        elif key == "max_latency_ms":
            check(key, o.latency_ms is not None and o.latency_ms <= val, f"{o.latency_ms} ms, want <= {val}")
        else:
            check(key, False, f"unknown expectation '{key}'")
    return out


def summarize(checks: list[dict]) -> tuple[bool, float]:
    if not checks:
        return True, 1.0
    n = sum(c["passed"] for c in checks)
    return n == len(checks), n / len(checks)
