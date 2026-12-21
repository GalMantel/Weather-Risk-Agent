from __future__ import annotations

import json
import time

from pydantic import BaseModel

from app.agent.llm.base import (LLMResult, classify_http, parse_model, rejects_temperature,
                                split_system)

TOOL_NAME = "respond"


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
        """Schema enforcement: the model is forced to call one tool whose input_schema is the
        response model's JSON Schema, so the reply is a structured tool input, not free text."""
        system, rest = split_system(messages)
        t0 = time.perf_counter()
        kwargs = {"model": self.model, "max_tokens": 4096, "system": system, "messages": rest,
                  "timeout": timeout,
                  "tools": [{"name": TOOL_NAME, "description": "Return the final structured reply.",
                             "input_schema": response_model.model_json_schema()}],
                  "tool_choice": {"type": "tool", "name": TOOL_NAME}}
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
        latency = int((time.perf_counter() - t0) * 1000)
        tool_input = next((b.input for b in resp.content if getattr(b, "type", None) == "tool_use"), None)
        # Text is only a fallback for a reply without the tool block; it is validated the same way.
        raw = json.dumps(tool_input) if tool_input is not None else \
            "".join(getattr(b, "text", "") for b in resp.content)
        parsed = parse_model(response_model, raw)
        return LLMResult(parsed, raw, resp.usage.input_tokens, resp.usage.output_tokens,
                         latency, self.name, self.model)
