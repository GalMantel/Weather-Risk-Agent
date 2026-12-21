"""Retry + fallback across providers. Callers see only the result / a clean error."""
from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

from pydantic import BaseModel

from app.agent.llm.base import LLMError, LLMProvider, LLMResult
from app.observability.logging import get_logger

log = get_logger("llm")
AttemptLogger = Callable[[dict], None]


class LLMUnavailable(Exception):
    """All providers/attempts failed."""


def label(p: LLMProvider) -> str:
    """"provider:model" (just "provider" for providers without a model attribute)."""
    model = getattr(p, "model", "")
    return f"{p.name}:{model}" if model else p.name


class LLMRouter:
    """Tries each provider in order (e.g. Claude -> cheaper Claude -> OpenAI); each gets
    `max_retries` attempts for retryable errors, non-retryable errors skip to the next."""

    def __init__(self, *providers: LLMProvider, max_retries: int = 2, timeout: float = 45,
                 backoff_s: float = 0.5, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self.providers = [p for p in providers if p is not None]
        self.max_retries, self.timeout, self.backoff_s, self.sleep = max_retries, timeout, backoff_s, sleep

    @property
    def primary(self) -> LLMProvider:
        return self.providers[0]

    @property
    def fallback(self) -> LLMProvider | None:
        return self.providers[1] if len(self.providers) > 1 else None

    async def complete(self, messages: list[dict], response_model: type[BaseModel], *,
                       tools=None, on_attempt: AttemptLogger | None = None) -> LLMResult:
        errors: list[str] = []
        for depth, provider in enumerate(self.providers):
            msgs = list(messages)
            for attempt in range(self.max_retries):
                try:
                    res = await provider.complete(msgs, response_model, tools=tools,
                                                  timeout=self.timeout)
                except LLMError as e:
                    errors.append(f"{provider.name}: {e}")
                    if on_attempt:
                        on_attempt({"provider": provider.name, "model": getattr(provider, "model", ""),
                                    "attempt": attempt + 1, "error": str(e), "kind": e.kind})
                    log.warning("llm_attempt_failed", provider=provider.name,
                                model=getattr(provider, "model", ""), attempt=attempt + 1,
                                kind=e.kind, error=str(e)[:200])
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
                    on_attempt({"provider": provider.name, "model": getattr(provider, "model", ""),
                                "attempt": attempt + 1, "latency_ms": res.latency_ms,
                                "tokens_in": res.tokens_in, "tokens_out": res.tokens_out})
                log.info("llm_answered", provider=provider.name, model=getattr(provider, "model", ""),
                         attempt=attempt + 1, chain_position=depth + 1, chain_length=len(self.providers),
                         used_fallback=depth > 0, latency_ms=res.latency_ms)
                return res
        raise LLMUnavailable("; ".join(errors) or "no LLM provider configured")


def build_router(settings) -> LLMRouter | None:
    """Chain from env: LLM_PRIMARY then LLM_FALLBACK, in that order. The anthropic entry expands
    to its main model then the cheaper ANTHROPIC_FALLBACK_MODEL (e.g. Haiku), so the default
    chain is Claude -> cheaper Claude -> OpenAI. Providers without a key are skipped (warned)."""
    from app.agent.llm.anthropic import AnthropicProvider
    from app.agent.llm.openai import OpenAIProvider

    def anthropic_models() -> list[AnthropicProvider]:
        models = [settings.anthropic_model]
        cheap = (settings.anthropic_fallback_model or "").strip()
        if cheap and cheap != settings.anthropic_model:
            models.append(cheap)
        return [AnthropicProvider(settings.anthropic_api_key, m, temperature=settings.anthropic_temperature)
                for m in models]

    makers = {
        "anthropic": (settings.anthropic_api_key, anthropic_models),
        "openai": (settings.openai_api_key,
                   lambda: [OpenAIProvider(settings.openai_api_key, settings.openai_model,
                                           temperature=settings.openai_temperature)]),
    }
    chain: list = []
    seen: set[str] = set()
    for name in (settings.llm_primary, settings.llm_fallback):
        key, make = makers.get(name, ("", None))
        if make is None or name in seen:
            continue
        seen.add(name)
        if key:
            chain += make()
        else:
            log.warning("llm_provider_disabled", provider=name, reason="no API key")
    if not chain:
        return None
    if len({p.name for p in chain}) == 1:
        log.warning("llm_no_cross_provider_fallback", only=chain[0].name)
    log.info("llm_chain", chain=[label(p) for p in chain])
    return LLMRouter(*chain, max_retries=settings.llm_max_retries, timeout=settings.llm_timeout_s)
