"""LLM provider protocol and shared types."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import BaseModel


class LLMError(Exception):
    """Provider failure. retryable=True for timeout / 5xx / 429 / invalid output."""

    def __init__(self, message: str, retryable: bool = True, kind: str = "error"):
        super().__init__(message)
        self.retryable, self.kind = retryable, kind


@dataclass
class LLMResult:
    parsed: BaseModel
    raw_text: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    provider: str
    model: str = ""


class LLMProvider(Protocol):
    name: str

    async def complete(self, messages: list[dict], response_model: type[BaseModel], *,
                       tools: list[dict] | None = None, timeout: float = 45) -> LLMResult: ...


def extract_json(text: str) -> str:
    """Pull the JSON object out of a reply (tolerates code fences / prose)."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1].rsplit("```", 1)[0]
    a, b = t.find("{"), t.rfind("}")
    return t[a:b + 1] if a != -1 and b > a else t


def schema_instruction(model: type[BaseModel]) -> str:
    import json
    return ("Reply with ONLY a JSON object (no prose, no code fences) matching this JSON Schema:\n"
            + json.dumps(model.model_json_schema()))


_STRICT_DROP = {"default", "title", "discriminator", "minimum", "maximum", "minLength", "maxLength",
                "minItems", "maxItems", "format", "pattern"}


def strict_schema(model: type[BaseModel]) -> dict:
    """JSON Schema for OpenAI strict structured outputs: every object closed
    (additionalProperties false, all properties required), oneOf -> anyOf, unsupported keywords
    dropped. Dropped constraints are still enforced afterwards by Pydantic validation."""
    def walk(node):
        if isinstance(node, list):
            return [walk(x) for x in node]
        if not isinstance(node, dict):
            return node
        out = {}
        for k, v in node.items():
            if k in _STRICT_DROP:
                continue
            out["anyOf" if k == "oneOf" else k] = walk(v) if k not in ("properties", "$defs") else \
                {pk: walk(pv) for pk, pv in v.items()}
        if out.get("type") == "object" or "properties" in out:
            out["additionalProperties"] = False
            out["required"] = list(out.get("properties", {}))
        return out
    return walk(model.model_json_schema())


def split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    return system, [m for m in messages if m["role"] != "system"]


def parse_model(model: type[BaseModel], raw: str) -> BaseModel:
    from pydantic import ValidationError
    try:
        return model.model_validate_json(extract_json(raw))
    except ValidationError as e:
        err = LLMError(f"Invalid output: {e}", retryable=True, kind="invalid_output")
        err.raw = raw  # type: ignore[attr-defined]
        raise err from e


def classify_http(exc: Any) -> LLMError:
    status = getattr(exc, "status_code", None)
    name = type(exc).__name__
    if "Timeout" in name or "Connection" in name:
        return LLMError(f"{name}: {exc}", True, "timeout")
    if status == 429 or (status is not None and status >= 500):
        return LLMError(f"{name} {status}: {exc}", True, f"http_{status}")
    return LLMError(f"{name} {status}: {exc}", False, f"http_{status}")


def rejects_forced_tool_choice(exc: Any) -> bool:
    """True if the API said a forced tool_choice ("tool"/"any") is not supported for this model."""
    msg = str(exc).lower()
    return "tool_choice" in msg and (
        getattr(exc, "status_code", None) == 400 or "not supported" in msg or "unsupported" in msg)


def rejects_temperature(exc: Any) -> bool:
    """True if the API said the `temperature` parameter is not accepted for this model
    (HTTP 400 / TypeError from the SDK mentioning temperature)."""
    msg = str(exc).lower()
    return "temperature" in msg and (
        getattr(exc, "status_code", None) == 400 or isinstance(exc, TypeError)
        or "unsupported" in msg or "does not support" in msg or "unexpected keyword" in msg)
