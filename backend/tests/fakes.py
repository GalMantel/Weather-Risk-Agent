from pydantic import BaseModel

from app.agent.llm.base import LLMError, LLMResult


class FakeProvider:
    """Scripted provider: each item is a BaseModel instance to return or an LLMError to raise."""

    def __init__(self, name: str, script: list):
        self.name, self.script, self.calls = name, list(script), []

    async def complete(self, messages, response_model: type[BaseModel], *, tools=None, timeout=45):
        self.calls.append(messages)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResult(item, item.model_dump_json(), 10, 5, 1, self.name)


def invalid(raw="nope"):
    e = LLMError("Invalid output: x", True, "invalid_output")
    e.raw = raw
    return e


async def no_sleep(_):
    return None
