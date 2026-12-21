"""Per-model token prices, used to turn recorded token counts into estimated spend.

Prices are USD per 1M tokens (input, output), list prices for the first-party APIs:
Claude rates checked 2026-12 against Anthropic's published model table; the OpenAI rate is the
published gpt-4o list price. Override any of them with MODEL_PRICING_JSON.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

DEFAULT_PRICING: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
}


@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float


def load_pricing(override_json: str = "") -> dict[str, Price]:
    table = dict(DEFAULT_PRICING)
    if override_json.strip():
        try:
            for model, pair in json.loads(override_json).items():
                table[str(model).lower()] = (float(pair[0]), float(pair[1]))
        except (ValueError, TypeError, IndexError, AttributeError):
            pass  # bad override: keep defaults rather than break the admin page
    return {k: Price(*v) for k, v in table.items()}


def split_provider(label: str | None) -> tuple[str, str]:
    """'anthropic:claude-sonnet-5-5' -> ('anthropic', 'claude-sonnet-5-5'); 'stub' -> ('stub', 'stub')."""
    if not label:
        return "unknown", "unknown"
    provider, _, model = label.partition(":")
    return provider, (model or provider)


def step_cost(pricing: dict[str, Price], model: str, tokens_in: int | None,
              tokens_out: int | None) -> tuple[float, bool]:
    """(USD, priced?). Unknown models cost $0 and are reported as unpriced."""
    p = pricing.get(model.lower())
    if p is None:
        return 0.0, False
    return ((tokens_in or 0) * p.input_per_mtok + (tokens_out or 0) * p.output_per_mtok) / 1_000_000, True
