"""Estimated model cost from token usage, in US dollars.

List prices per million tokens for the Claude API, as of December 2026. Cache writes are
priced for the default 5-minute cache (1.25 times input); cache reads are far cheaper than
input, which is why an append-only history matters. An unknown model has no estimate.

Claude Haiku 5.5 is priced for prompts up to 100,000 tokens, the tier every diagnosis
falls in: a case reads about 45,000 tokens in all. Its prices are five times higher above
that tier, so a much longer prefix would need a second entry here.

The table covers the models the agent asks for (`sr_agent.model_profiles`) and the models
a refusal fallback can hand a turn to (Claude Opus 5 and Opus 4.8 for Opus 5.5, Claude
Sonnet 5 for Sonnet 5.5), so a run with a fallback turn still has a cost.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sr_agent.model import TokenUsage


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_write: float
    cache_read: float


PRICES: dict[str, Price] = {
    "claude-opus-5-5": Price(input=4.00, output=20.00, cache_write=5.00, cache_read=0.20),
    "claude-sonnet-5-5": Price(input=2.00, output=10.00, cache_write=2.50, cache_read=0.20),
    "claude-haiku-5-5": Price(input=0.10, output=0.50, cache_write=0.125, cache_read=0.01),
    "claude-haiku-4-5": Price(input=1.00, output=5.00, cache_write=1.25, cache_read=0.10),
    "claude-opus-5": Price(input=5.00, output=25.00, cache_write=6.25, cache_read=0.50),
    "claude-opus-4-8": Price(input=5.00, output=25.00, cache_write=6.25, cache_read=0.50),
    "claude-sonnet-5": Price(input=2.00, output=10.00, cache_write=2.50, cache_read=0.20),
    "claude-fable-5-1": Price(input=10.00, output=50.00, cache_write=12.50, cache_read=0.25),
}


_SNAPSHOT_DATE = re.compile(r"-\d{8}$")


def canonical_model(model: str) -> str:
    """The alias of a dated snapshot id: a reply may name `claude-haiku-4-5-20251001` for a
    request to `claude-haiku-4-5`. Other ids are returned unchanged."""
    return _SNAPSHOT_DATE.sub("", model)


def cost_usd(model: str, usage: TokenUsage) -> float | None:
    price = PRICES.get(model) or PRICES.get(canonical_model(model))
    if price is None:
        return None
    return (
        usage.input_tokens * price.input
        + usage.cache_creation_input_tokens * price.cache_write
        + usage.cache_read_input_tokens * price.cache_read
        + usage.output_tokens * price.output
    ) / 1_000_000
