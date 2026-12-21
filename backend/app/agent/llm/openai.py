from __future__ import annotations

import time

from pydantic import BaseModel

from app.agent.llm.base import (LLMResult, classify_http, parse_model, rejects_temperature,
                                schema_instruction, strict_schema)


def rejects_schema(exc) -> bool:
    """True if the API refused the json_schema response_format itself (HTTP 400 naming it)."""
    msg = str(exc).lower()
    return getattr(exc, "status_code", None) == 400 and ("response_format" in msg or "schema" in msg)


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str, client=None, temperature: float | None = None):
        if client is None:
            import openai
            client = openai.AsyncOpenAI(api_key=api_key)
        self.client, self.model = client, model
        # None = do not send it (reasoning models such as gpt-5.x reject it).
        self.temperature = temperature
        self.use_schema = True  # flipped off if the API rejects json_schema for this model

    async def complete(self, messages, response_model: type[BaseModel], *, tools=None,
                       timeout: float = 45) -> LLMResult:
        """Schema enforcement: strict `json_schema` response_format (constrained decoding)."""
        t0 = time.perf_counter()

        def build() -> dict:
            msgs = [dict(m) for m in messages]
            if self.use_schema:
                rf = {"type": "json_schema", "json_schema": {
                    "name": response_model.__name__, "strict": True,
                    "schema": strict_schema(response_model)}}
            else:
                msgs.insert(0, {"role": "system", "content": schema_instruction(response_model)})
                rf = {"type": "json_object"}
            kw = {"model": self.model, "messages": msgs, "timeout": timeout, "response_format": rf}
            if self.temperature is not None:
                kw["temperature"] = self.temperature
            return kw

        try:
            resp = None
            for _ in range(3):  # at most: drop temperature, then drop json_schema
                kwargs = build()
                try:
                    resp = await self.client.chat.completions.create(**kwargs)
                    break
                except Exception as e:
                    if "temperature" in kwargs and rejects_temperature(e):
                        self.temperature = None
                    elif self.use_schema and rejects_schema(e):
                        self.use_schema = False
                    else:
                        raise
            if resp is None:
                raise RuntimeError("OpenAI request failed after parameter fallbacks")
        except Exception as e:
            raise classify_http(e) from e
        raw = resp.choices[0].message.content or ""
        latency = int((time.perf_counter() - t0) * 1000)
        usage = resp.usage
        parsed = parse_model(response_model, raw)
        return LLMResult(parsed, raw, usage.prompt_tokens, usage.completion_tokens, latency, self.name,
                         self.model)
