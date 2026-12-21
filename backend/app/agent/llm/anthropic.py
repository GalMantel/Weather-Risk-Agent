from __future__ import annotations

import time

from pydantic import BaseModel

from app.agent.llm.base import (LLMResult, classify_http, parse_model, rejects_temperature,
                                schema_instruction, split_system)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, client=None, temperature: float | None = None):
        if client is None:
            import anthropic
            client = anthropic.AsyncAnthropic(api_key=api_key)
        self.client, self.model = client, model
        # None = do not send it (some models reject the parameter). If a configured value is
        # rejected by the API we drop it for the rest of the process.
        self.temperature = temperature

    async def complete(self, messages, response_model: type[BaseModel], *, tools=None,
                       timeout: float = 45) -> LLMResult:
        system, rest = split_system(messages)
        system = f"{system}\n\n{schema_instruction(response_model)}"
        t0 = time.perf_counter()
        kwargs = {"model": self.model, "max_tokens": 4096, "system": system, "messages": rest,
                  "timeout": timeout}
        try:
            if self.temperature is not None:
                kwargs["temperature"] = self.temperature
            try:
                resp = await self.client.messages.create(**kwargs)
            except Exception as e:
                if "temperature" not in kwargs or not rejects_temperature(e):
                    raise
                self.temperature = None
                del kwargs["temperature"]
                resp = await self.client.messages.create(**kwargs)
        except Exception as e:
            raise classify_http(e) from e
        raw = "".join(getattr(b, "text", "") for b in resp.content)
        latency = int((time.perf_counter() - t0) * 1000)
        parsed = parse_model(response_model, raw)
        return LLMResult(parsed, raw, resp.usage.input_tokens, resp.usage.output_tokens,
                         latency, self.name, self.model)
