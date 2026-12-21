import pytest

from app.agent import schemas as S
from app.agent.llm.base import LLMError
from app.agent.llm.router import LLMRouter, LLMUnavailable
from tests.fakes import FakeProvider, invalid, no_sleep

OK = S.AgentPlan(intent="rank")


async def test_retry_then_success():
    p = FakeProvider("a", [LLMError("503", True, "http_503"), OK])
    r = await LLMRouter(p, max_retries=2, sleep=no_sleep).complete([], S.AgentPlan)
    assert r.provider == "a" and len(p.calls) == 2


async def test_fallback_after_primary_exhausted():
    a = FakeProvider("a", [LLMError("t", True, "timeout")] * 2)
    b = FakeProvider("b", [OK])
    log = []
    r = await LLMRouter(a, b, sleep=no_sleep).complete([], S.AgentPlan, on_attempt=log.append)
    assert r.provider == "b" and sum(1 for x in log if x.get("error")) == 2


async def test_invalid_json_feeds_error_back():
    a = FakeProvider("a", [invalid("garbage"), OK])
    await LLMRouter(a, sleep=no_sleep).complete([{"role": "user", "content": "q"}], S.AgentPlan)
    assert "failed validation" in a.calls[1][-1]["content"]


async def test_all_fail_clean_error():
    a = FakeProvider("a", [LLMError("x", True)] * 2)
    b = FakeProvider("b", [LLMError("y", True)] * 2)
    with pytest.raises(LLMUnavailable):
        await LLMRouter(a, b, sleep=no_sleep).complete([], S.AgentPlan)


async def test_non_retryable_skips_to_fallback():
    a = FakeProvider("a", [LLMError("401", False, "http_401")])
    b = FakeProvider("b", [OK])
    r = await LLMRouter(a, b, sleep=no_sleep).complete([], S.AgentPlan)
    assert r.provider == "b" and len(a.calls) == 1


def test_build_router_without_keys(caplog):
    from app.agent.llm.router import build_router
    from app.config import Settings
    assert build_router(Settings(anthropic_api_key="", openai_api_key="")) is None
    r = build_router(Settings(anthropic_api_key="k", openai_api_key=""))
    assert r.primary.name == "anthropic" and r.fallback is None


# --- real provider classes, fake SDK clients: Anthropic forced to fail -> OpenAI answers ---------

async def test_fallback_to_openai_when_anthropic_call_fails():
    import json
    from types import SimpleNamespace as NS

    from app.agent.llm.anthropic import AnthropicProvider
    from app.agent.llm.openai import OpenAIProvider

    class BoomAnthropic:
        calls = 0

        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                BoomAnthropic.calls += 1
                raise RuntimeError("forced anthropic failure")

    seen = {}

    class FakeOpenAI:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                @staticmethod
                async def create(**kw):
                    seen.update(kw)
                    msg = NS(content=json.dumps({"intent": "rank"}))
                    return NS(choices=[NS(message=msg)], usage=NS(prompt_tokens=3, completion_tokens=2))

    primary = AnthropicProvider("k", "claude-sonnet-5-5", client=BoomAnthropic)
    fallback = OpenAIProvider("k", "gpt-5.1", client=FakeOpenAI)
    log = []
    r = await LLMRouter(primary, fallback, max_retries=2, sleep=no_sleep).complete(
        [{"role": "user", "content": "q"}], S.AgentPlan, on_attempt=log.append)
    assert r.provider == "openai" and r.parsed.intent == "rank"
    assert seen["model"] == "gpt-5.1"
    assert [x["provider"] for x in log] == ["anthropic", "openai"]  # non-retryable error: no retry, straight to fallback


def test_openai_model_name_is_lowercased(monkeypatch):
    from app.config import Settings
    monkeypatch.setenv("OPENAI_MODEL", "GPT-5.1")
    assert Settings(_env_file=None).openai_model == "gpt-5.1"
