"""Retry + fallback across providers. Callers see only the result / a clean error."""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from pydantic import BaseModel

from app.agent.llm.base import LLMError, LLMProvider, LLMResult

log = logging.getLogger(__name__)
AttemptLogger = Callable[[dict], None]


class LLMUnavailable(Exception):
    """All providers/attempts failed."""


class LLMRouter:
    def __init__(self, primary: LLMProvider, fallback: LLMProvider | None = None, *,
                 max_retries: int = 2, timeout: float = 45, backoff_s: float = 0.5,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self.primary, self.fallback = primary, fallback
        self.max_retries, self.timeout, self.backoff_s, self.sleep = max_retries, timeout, backoff_s, sleep

    async def complete(self, messages: list[dict], response_model: type[BaseModel], *,
                       tools=None, on_attempt: AttemptLogger | None = None) -> LLMResult:
        errors: list[str] = []
        for provider in [p for p in (self.primary, self.fallback) if p is not None]:
            msgs = list(messages)
            for attempt in range(self.max_retries):
                try:
                    res = await provider.complete(msgs, response_model, tools=tools,
                                                  timeout=self.timeout)
                except LLMError as e:
                    errors.append(f"{provider.name}: {e}")
                    if on_attempt:
                        on_attempt({"provider": provider.name, "attempt": attempt + 1,
                                    "error": str(e), "kind": e.kind})
                    if not e.retryable:
                        break
                    if e.kind == "invalid_output":  # feed the validation error back
                        msgs = list(messages) + [
                            {"role": "assistant", "content": getattr(e, "raw", "") or "(invalid)"},
                            {"role": "user", "content": f"Your reply failed validation: {e}. "
                                                        "Reply again with valid JSON only."}]
                    if attempt + 1 < self.max_retries:
                        await self.sleep(self.backoff_s * (2 ** attempt))
                    continue
                if on_attempt:
                    on_attempt({"provider": provider.name, "attempt": attempt + 1,
                                "latency_ms": res.latency_ms, "tokens_in": res.tokens_in,
                                "tokens_out": res.tokens_out})
                return res
        raise LLMUnavailable("; ".join(errors) or "no LLM provider configured")


def build_router(settings) -> LLMRouter | None:
    """Primary/fallback from env. One key missing -> no fallback, warn. None if neither."""
    from app.agent.llm.anthropic import AnthropicProvider
    from app.agent.llm.openai import OpenAIProvider

    makers = {
        "anthropic": (settings.anthropic_api_key,
                      lambda: AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)),
        "openai": (settings.openai_api_key,
                   lambda: OpenAIProvider(settings.openai_api_key, settings.openai_model)),
    }
    chosen = []
    for name in (settings.llm_primary, settings.llm_fallback):
        key, make = makers.get(name, ("", None))
        if make and key and name not in [c.name for c in chosen]:
            chosen.append(make())
        elif not key:
            log.warning("No API key for LLM provider %r; it is disabled", name)
    if not chosen:
        return None
    if len(chosen) == 1:
        log.warning("Running without LLM fallback (only %s configured)", chosen[0].name)
    return LLMRouter(chosen[0], chosen[1] if len(chosen) > 1 else None,
                     max_retries=settings.llm_max_retries, timeout=settings.llm_timeout_s)
