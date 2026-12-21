from __future__ import annotations

import time

from pydantic import BaseModel

from app.agent.llm.base import (LLMResult, classify_http, parse_model, rejects_temperature,
                                schema_instruction)


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str, client=None, temperature: float | None = None):
        if client is None:
            import openai
            client = openai.AsyncOpenAI(api_key=api_key)
        self.client, self.model = client, model
        # None = do not send it (reasoning models such as gpt-5.x reject it).
        self.temperature = temperature

    async def complete(self, messages, response_model: type[BaseModel], *, tools=None,
                       timeout: float = 45) -> LLMResult:
        msgs = [dict(m) for m in messages]
        msgs.insert(0, {"role": "system", "content": schema_instruction(response_model)})
        t0 = time.perf_counter()
        kwargs = {"model": self.model, "messages": msgs, "timeout": timeout,
                  "response_format": {"type": "json_object"}}
        try:
            if self.temperature is not None:
                kwargs["temperature"] = self.temperature
            try:
                resp = await self.client.chat.completions.create(**kwargs)
            except Exception as e:
                if "temperature" not in kwargs or not rejects_temperature(e):
                    raise
                self.temperature = None
                del kwargs["temperature"]
                resp = await self.client.chat.completions.create(**kwargs)
        except Exception as e:
            raise classify_http(e) from e
        raw = resp.choices[0].message.content or ""
        latency = int((time.perf_counter() - t0) * 1000)
        usage = resp.usage
        parsed = parse_model(response_model, raw)
        return LLMResult(parsed, raw, usage.prompt_tokens, usage.completion_tokens, latency, self.name,
                         self.model)
