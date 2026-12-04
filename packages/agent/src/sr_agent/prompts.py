"""The diagnosis agent's system prompt (DESIGN.md section 7.4).

The method matches the MCP server's `diagnose_referral` prompt, so Claude Desktop users and
this agent work the same way. This copy is the one the evaluation tunes (T5.1). The prompt
holds nothing that changes between requests, such as the time, so the model API can cache it
with the tool definitions.

The texts live in promptdeck (ADR 0004): `sr-agent/diagnosis` (v1, and v2 with the decision
rules) and `sr-agent/diagnosis_knowledge_step`, committed as a mirror in `packages/agent/prompts/`.
Change one by publishing it through promptdeck and committing `promptdeck export`, never by
editing the mirror alone. Rendering is strict and deterministic, so equal inputs give the same
bytes (promptdeck's PD-TPL-5), which the model API's cache needs.

A run chooses the diagnosis prompt by version number, `active`, or the aliases `v1` and `v2`
that runs used before promptdeck, and records the version it rendered as a `PromptRecord`:
name, version and content hash (T8.2).
"""

from __future__ import annotations

import atexit
import re
import shutil
import tempfile
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

from promptdeck import Deck, PromptVersion, VersionNotFound
from pydantic import BaseModel, ConfigDict, Field

from sr_db.domain import FailureCode

PROMPT_NAME = "sr-agent/diagnosis"
KNOWLEDGE_STEP_NAME = "sr-agent/diagnosis_knowledge_step"
MIRROR = Path(__file__).resolve().parents[2] / "prompts"

# What `SRA_PROMPT`, `sra ask --prompt` and `sr-evals run --prompt` choose when not told:
# whichever version of the diagnosis prompt the store marks active.
PROMPT_VERSION = "active"
# The labels runs and reports recorded before promptdeck, and the version each one is.
PROMPT_ALIASES: dict[str, int] = {"v1": 1, "v2": 2}
# The knowledge step is pinned, not followed to its active version: the run record names only
# the diagnosis prompt, so a new step version must be a reviewed code change.
KNOWLEDGE_STEP_VERSION = 1

KNOWLEDGE_TOOLS = frozenset({"search_knowledge", "get_runbook"})


@cache
def prompt_deck() -> Deck:
    """A promptdeck store restored from the committed mirror, in a temporary SQLite file."""
    directory = Path(tempfile.mkdtemp(prefix="sr-agent-promptdeck-"))
    atexit.register(shutil.rmtree, directory, ignore_errors=True)
    deck = Deck.open(f"sqlite:///{directory / 'promptdeck.db'}", consumer="sr-agent", migrate=True)
    deck.import_mirror(MIRROR, restore=True, actor="sr-agent")
    return deck


class PromptRecord(BaseModel):
    """The prompt a run used: promptdeck's run record (C5), name, version and content hash.

    The hash is the template's, so equal records mean equal prompts whatever the variables.
    It is None for runs recorded before T8.2, which kept only a label.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    version: int = Field(ge=1)
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @property
    def label(self) -> str:
        short = f" sha256 {self.sha256[:12]}" if self.sha256 else ""
        return f"{self.name}@{self.version}{short}"

    @classmethod
    def legacy(cls, label: str) -> PromptRecord:
        """The record for a run that stored only `v1` or `v2`: the same text, hash unknown."""
        if label not in PROMPT_ALIASES:
            raise ValueError(f"unknown prompt label {label!r}; runs before T8.2 used v1 or v2")
        return cls(name=PROMPT_NAME, version=PROMPT_ALIASES[label])


@dataclass(frozen=True)
class SystemPrompt:
    text: str
    record: PromptRecord


def parse_prompt(value: str) -> int | Literal["active"]:
    """A version number, an alias for one, or `active`; anything else is a ValueError."""
    if value == "active":
        return "active"
    if value in PROMPT_ALIASES:
        return PROMPT_ALIASES[value]
    if re.fullmatch(r"[1-9][0-9]*", value):
        return int(value)
    raise ValueError(
        f"unknown prompt version {value!r}; give a version number, "
        f"{', '.join(PROMPT_ALIASES)} or active"
    )


def prompt_selector(value: str) -> str:
    """`value`, if `parse_prompt` accepts it: the check for settings and command lines."""
    parse_prompt(value)
    return value


def _select(deck: Deck, version: str | PromptVersion) -> PromptVersion:
    if isinstance(version, PromptVersion):
        # A candidate from promptdeck's eval gate, rendered as given (PD-GATE-1, T8.3).
        if version.name != PROMPT_NAME:
            raise ValueError(f"{version.name} is not {PROMPT_NAME}")
        return version
    wanted = parse_prompt(version)
    try:
        return deck.get(PROMPT_NAME, wanted)
    except VersionNotFound:
        raise ValueError(f"prompt {PROMPT_NAME} has no version {wanted}") from None


def _record(prompt: PromptVersion) -> PromptRecord:
    return PromptRecord(name=prompt.name, version=prompt.version, sha256=prompt.sha256)


def resolve_prompt(version: str = PROMPT_VERSION) -> PromptRecord:
    """The record of the version `version` selects, without rendering it."""
    return _record(_select(prompt_deck(), version))


def system_prompt(
    server_instructions: str,
    tools: set[str] | None = None,
    *,
    version: str | PromptVersion = PROMPT_VERSION,
) -> SystemPrompt:
    """The prompt for a run with these tools (the knowledge step only when it can be done),
    and the record of the version rendered. `version` selects one from the store, or is a
    candidate the eval gate hands over."""
    deck = prompt_deck()
    prompt = _select(deck, version)
    knowledge = ""
    if tools and tools >= KNOWLEDGE_TOOLS:
        knowledge = deck.render(deck.get(KNOWLEDGE_STEP_NAME, KNOWLEDGE_STEP_VERSION)).text
    values = {
        "codes": "\n".join(f"- {code.value}" for code in FailureCode),
        "instructions": server_instructions.strip(),
        "knowledge": knowledge,
    }
    return SystemPrompt(deck.render(prompt, values).text, _record(prompt))


def build_system_prompt(
    server_instructions: str,
    tools: set[str] | None = None,
    *,
    version: str | PromptVersion = PROMPT_VERSION,
) -> str:
    """The text of `system_prompt`."""
    return system_prompt(server_instructions, tools, version=version).text
