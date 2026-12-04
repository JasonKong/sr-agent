"""The diagnosis agent's system prompt (DESIGN.md section 7.4).

The method matches the MCP server's `diagnose_referral` prompt, so Claude Desktop users and
this agent work the same way. This copy is the one the evaluation tunes (T5.1); its version
goes into every run record. The prompt holds nothing that changes between requests, such
as the time, so the model API can cache it with the tool definitions.

The texts live in promptdeck (ADR 0004): `sr-agent/diagnosis` (v1, and v2 with the decision
rules) and `sr-agent/diagnosis_knowledge_step`, committed as a mirror in `packages/agent/prompts/`.
Change one by publishing it through promptdeck and committing `promptdeck export`, never by
editing the mirror alone. Rendering is strict and deterministic, so equal inputs give the same
bytes (promptdeck's PD-TPL-5), which the model API's cache needs.
"""

from __future__ import annotations

import atexit
import shutil
import tempfile
from functools import cache
from pathlib import Path

from promptdeck import Deck

from sr_db.domain import FailureCode

PROMPT_NAME = "sr-agent/diagnosis"
KNOWLEDGE_STEP_NAME = "sr-agent/diagnosis_knowledge_step"
MIRROR = Path(__file__).resolve().parents[2] / "prompts"

PROMPT_VERSION = "v1"
# The versions `SRA_PROMPT`, `sra ask --prompt` and `sr-evals run --prompt` accept, and the
# promptdeck version each one is.
PROMPT_VERSIONS: dict[str, int] = {"v1": 1, "v2": 2}

KNOWLEDGE_TOOLS = frozenset({"search_knowledge", "get_runbook"})


@cache
def prompt_deck() -> Deck:
    """A promptdeck store restored from the committed mirror, in a temporary SQLite file."""
    directory = Path(tempfile.mkdtemp(prefix="sr-agent-promptdeck-"))
    atexit.register(shutil.rmtree, directory, ignore_errors=True)
    deck = Deck.open(f"sqlite:///{directory / 'promptdeck.db'}", consumer="sr-agent", migrate=True)
    deck.import_mirror(MIRROR, restore=True, actor="sr-agent")
    return deck


def build_system_prompt(
    server_instructions: str, tools: set[str] | None = None, *, version: str = PROMPT_VERSION
) -> str:
    """The prompt for a run with these tools: the knowledge step only when it can be done."""
    if version not in PROMPT_VERSIONS:
        raise ValueError(f"unknown prompt version {version!r}; choose {', '.join(PROMPT_VERSIONS)}")
    deck = prompt_deck()
    knowledge = ""
    if tools and tools >= KNOWLEDGE_TOOLS:
        knowledge = deck.render(deck.get(KNOWLEDGE_STEP_NAME)).text
    values = {
        "codes": "\n".join(f"- {code.value}" for code in FailureCode),
        "instructions": server_instructions.strip(),
        "knowledge": knowledge,
    }
    return deck.render(deck.get(PROMPT_NAME, PROMPT_VERSIONS[version]), values).text
