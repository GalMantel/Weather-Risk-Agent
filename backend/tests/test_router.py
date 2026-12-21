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
    # no OpenAI key: chain is Claude -> cheaper Claude only
    assert [p.name for p in r.providers] == ["anthropic", "anthropic"]
    r = build_router(Settings(anthropic_api_key="k", openai_api_key="", anthropic_fallback_model=""))
    assert len(r.providers) == 1 and r.fallback is None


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


def test_build_router_chain_claude_then_haiku_then_openai():
    from app.agent.llm.router import build_router, label
    from app.config import Settings
    r = build_router(Settings(anthropic_api_key="a", openai_api_key="o", openai_model="GPT-5.1",
                              anthropic_model="claude-sonnet-5-5", anthropic_fallback_model="claude-haiku-5-5"))
    assert [label(p) for p in r.providers] == [
        "anthropic:claude-sonnet-5-5", "anthropic:claude-haiku-5-5", "openai:gpt-5.1"]


def test_temperature_is_per_provider_and_off_by_default():
    from app.agent.llm.router import build_router
    from app.config import Settings
    r = build_router(Settings(anthropic_api_key="a", openai_api_key="o"))
    assert all(p.temperature is None for p in r.providers)
    r = build_router(Settings(anthropic_api_key="a", openai_api_key="o", openai_temperature=0.2,
                              anthropic_temperature=""))
    temps = {p.name: p.temperature for p in r.providers}
    assert temps == {"anthropic": None, "openai": 0.2}


def test_dotenv_beats_process_env_for_model_names(tmp_path, monkeypatch):
    from app.config import Settings
    envf = tmp_path / ".env"
    envf.write_text("OPENAI_MODEL=gpt-4o\n")
    monkeypatch.setenv("OPENAI_MODEL", "GPT-5.1")               # stray global variable
    assert Settings(_env_file=envf).openai_model == "gpt-4o"
    assert Settings(_env_file=None).openai_model == "gpt-5.1"   # no .env: env still works (lowercased)


async def _answer_with(chain, log):
    from app.agent.llm.router import LLMRouter
    return await LLMRouter(*chain, max_retries=2, sleep=no_sleep).complete(
        [{"role": "user", "content": "q"}], S.AgentPlan, on_attempt=log.append)


async def test_chain_sonnet_fails_haiku_answers_and_logs_model(caplog):
    import logging
    caplog.set_level(logging.INFO, logger="llm")
    from app.agent.llm.anthropic import AnthropicProvider
    from app.agent.llm.openai import OpenAIProvider
    import json
    from types import SimpleNamespace as NS

    class Boom:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                raise RuntimeError("sonnet down")

    class Haiku:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                assert kw["model"] == "claude-haiku-5-5" and "temperature" not in kw
                return NS(content=[NS(text=json.dumps({"intent": "rank"}))],
                          usage=NS(input_tokens=4, output_tokens=2))

    class NeverOpenAI:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                @staticmethod
                async def create(**kw):
                    raise AssertionError("OpenAI must not be called when Haiku answers")

    class ByModel:  # routes by model so one fake serves both Claude entries
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                return await (Boom if kw["model"] == "claude-sonnet-5-5" else Haiku).messages.create(**kw)

    log = []
    r = await _answer_with([AnthropicProvider("k", "claude-sonnet-5-5", client=ByModel),
                            AnthropicProvider("k", "claude-haiku-5-5", client=ByModel),
                            OpenAIProvider("k", "gpt-4o", client=NeverOpenAI)], log)
    assert (r.provider, r.model) == ("anthropic", "claude-haiku-5-5")
    assert [(x["provider"], x["model"]) for x in log] == [
        ("anthropic", "claude-sonnet-5-5"), ("anthropic", "claude-haiku-5-5")]
    text = caplog.text
    assert "llm_answered" in text and "claude-haiku-5-5" in text and "'used_fallback': True" in text
    assert "llm_attempt_failed" in text and "claude-sonnet-5-5" in text


async def test_temperature_dropped_and_retried_when_model_rejects_it():
    from app.agent.llm.openai import OpenAIProvider
    import json
    from types import SimpleNamespace as NS

    class Reject(Exception):
        status_code = 400

    calls = []

    class Client:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                @staticmethod
                async def create(**kw):
                    calls.append("temperature" in kw)
                    if "temperature" in kw:
                        raise Reject("Unsupported value: 'temperature' does not support 0.2 with this model")
                    return NS(choices=[NS(message=NS(content=json.dumps({"intent": "rank"})))],
                              usage=NS(prompt_tokens=1, completion_tokens=1))

    p = OpenAIProvider("k", "gpt-5.1", client=Client, temperature=0.2)
    r = await p.complete([{"role": "user", "content": "q"}], S.AgentPlan)
    assert r.model == "gpt-5.1" and calls == [True, False] and p.temperature is None
    await p.complete([{"role": "user", "content": "q"}], S.AgentPlan)
    assert calls == [True, False, False]                          # not sent again


# --- provider-level schema enforcement ------------------------------------------------------------

async def test_anthropic_forces_tool_use_with_schema():
    import json
    from types import SimpleNamespace as NS

    from app.agent.llm.anthropic import TOOL_NAME, AnthropicProvider

    seen = {}

    class Client:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                seen.update(kw)
                block = NS(type="tool_use", input={"intent": "rank", "tool_calls": [
                    {"name": "rank_hubs", "args": {"hazard": "winter"}}]})
                return NS(content=[block], usage=NS(input_tokens=1, output_tokens=1))

    r = await AnthropicProvider("k", "m", client=Client).complete(
        [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}], S.AgentPlan)
    assert seen["tool_choice"] == {"type": "tool", "name": TOOL_NAME}
    assert seen["tools"][0]["input_schema"] == S.AgentPlan.model_json_schema()
    assert r.parsed.tool_calls[0].args.hazard == "winter"
    assert json.loads(r.raw_text)["intent"] == "rank"


async def test_anthropic_drops_forced_tool_choice_when_rejected():
    from types import SimpleNamespace as NS

    from app.agent.llm.anthropic import AnthropicProvider

    class Reject(Exception):
        status_code = 400

    calls = []

    class Client:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                calls.append(dict(kw))
                if "temperature" in kw:
                    raise Reject("400 temperature is not supported for this model")
                if kw["tool_choice"]["type"] == "tool":
                    raise Reject('400 tool_choice: type "tool" and "any" are not supported')
                block = NS(type="tool_use", input={"intent": "rank", "tool_calls": [
                    {"name": "rank_hubs", "args": {"hazard": "winter"}}]})
                return NS(content=[block], usage=NS(input_tokens=1, output_tokens=1))

    p = AnthropicProvider("k", "m", client=Client, temperature=0.2)
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}]
    r = await p.complete(msgs, S.AgentPlan)
    assert r.parsed.tool_calls[0].args.hazard == "winter"
    assert len(calls) == 3 and calls[-1]["tool_choice"] == {"type": "auto"}
    assert "respond" in calls[-1]["system"] and "temperature" not in calls[-1]
    await p.complete(msgs, S.AgentPlan)
    assert len(calls) == 4 and calls[-1]["tool_choice"] == {"type": "auto"}   # learned, no failed call


async def test_anthropic_tool_input_failing_schema_is_invalid_output():
    from types import SimpleNamespace as NS

    from app.agent.llm.anthropic import AnthropicProvider

    class Client:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                block = NS(type="tool_use", input={"intent": "rank", "tool_calls": [
                    {"name": "rank_hubs", "args": {"top_n": 99}}]})
                return NS(content=[block], usage=NS(input_tokens=1, output_tokens=1))

    with pytest.raises(LLMError) as e:
        await AnthropicProvider("k", "m", client=Client).complete([], S.AgentPlan)
    assert e.value.kind == "invalid_output"


async def test_openai_sends_strict_json_schema_and_falls_back_if_rejected():
    import json
    from types import SimpleNamespace as NS

    from app.agent.llm.openai import OpenAIProvider

    formats = []

    class Reject(Exception):
        status_code = 400

    class Client:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                @staticmethod
                async def create(**kw):
                    formats.append(kw["response_format"]["type"])
                    if kw["response_format"]["type"] == "json_schema":
                        assert kw["response_format"]["json_schema"]["strict"] is True
                        raise Reject("Invalid schema for response_format 'AgentPlan'")
                    return NS(choices=[NS(message=NS(content=json.dumps({"intent": "rank"})))],
                              usage=NS(prompt_tokens=1, completion_tokens=1))

    p = OpenAIProvider("k", "gpt-4o", client=Client)
    assert (await p.complete([], S.AgentPlan)).parsed.intent == "rank"
    await p.complete([], S.AgentPlan)
    assert formats == ["json_schema", "json_object", "json_object"]


def test_strict_schema_is_closed_and_has_no_unsupported_keywords():
    from app.agent.llm.base import strict_schema

    def walk(n):
        if isinstance(n, dict):
            if "properties" in n:
                assert n["additionalProperties"] is False and set(n["required"]) == set(n["properties"])
            assert not {"oneOf", "discriminator", "default"} & set(n)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    for m in (S.AgentPlan, S.AgentResponse):
        walk(strict_schema(m))
