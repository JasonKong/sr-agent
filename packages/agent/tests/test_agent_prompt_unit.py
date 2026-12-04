"""The system prompt: complete, consistent with the server's tools, and stable."""

import asyncio
import hashlib
import re
from dataclasses import replace
from pathlib import Path

import pytest
from mcp import Client

from sr_agent.prompts import (
    MIRROR,
    PROMPT_NAME,
    PROMPT_VERSION,
    PromptRecord,
    build_system_prompt,
    parse_prompt,
    prompt_deck,
    resolve_prompt,
    system_prompt,
)
from sr_db.domain import FailureCode
from sr_mcp.server import INSTRUCTIONS, create_server
from sr_mcp.testing import fake_deps

# The prompt as sr_agent.prompts built it with str.format before it moved to promptdeck (T8.1),
# for today's server instructions, with and without the knowledge tools.
GOLDEN = Path(__file__).parent / "golden"


def server_tool_names() -> set[str]:
    async def names() -> set[str]:
        async with Client(create_server(fake_deps())) as client:
            return {t.name for t in (await client.list_tools()).tools}

    return asyncio.run(names())


def test_every_tool_the_prompt_names_exists_on_the_server() -> None:
    prompt = build_system_prompt(INSTRUCTIONS)
    named = set(re.findall(r"\b(?:get|find|search|list)_[a-z_]+\b", prompt))

    assert named  # the method names tools
    assert named <= server_tool_names()


def test_every_root_cause_code_is_listed() -> None:
    prompt = build_system_prompt(INSTRUCTIONS)
    for code in FailureCode:
        assert code.value in prompt


def test_the_server_instructions_are_included_verbatim() -> None:
    assert INSTRUCTIONS.strip() in build_system_prompt(INSTRUCTIONS)


def test_the_prompt_is_stable_so_it_can_be_cached() -> None:
    assert build_system_prompt(INSTRUCTIONS) == build_system_prompt(INSTRUCTIONS)
    assert PROMPT_VERSION == "active"


def test_the_knowledge_step_appears_only_with_the_knowledge_tools() -> None:
    with_rag = build_system_prompt(INSTRUCTIONS, server_tool_names())
    without_rag = build_system_prompt(
        INSTRUCTIONS, server_tool_names() - {"search_knowledge", "get_runbook"}
    )

    assert "search_knowledge" in with_rag
    assert "get_runbook" in with_rag
    assert "context, never evidence" in with_rag
    assert "search_knowledge" not in without_rag
    assert "get_runbook" not in without_rag


def test_prompt_v2_adds_decision_rules_to_v1() -> None:
    v1 = build_system_prompt(INSTRUCTIONS, server_tool_names(), version="v1")
    v2 = build_system_prompt(INSTRUCTIONS, server_tool_names(), version="v2")

    assert v1 == build_system_prompt(INSTRUCTIONS, server_tool_names())
    for rule in ("7 days", "24 hours", "token_expires_at", "as_of"):
        assert rule in v2
        assert rule not in v1
    assert v2 == build_system_prompt(INSTRUCTIONS, server_tool_names(), version="2")


@pytest.mark.parametrize(
    ("value", "expected"), [("active", "active"), ("v1", 1), ("v2", 2), ("1", 1), ("12", 12)]
)
def test_a_prompt_is_chosen_by_version_number_alias_or_active(
    value: str, expected: int | str
) -> None:
    assert parse_prompt(value) == expected


@pytest.mark.parametrize("value", ["v9", "0", "-1", "1.0", "latest", "", "v1 "])
def test_anything_else_is_refused_by_name(value: str) -> None:
    with pytest.raises(ValueError, match="prompt version"):
        parse_prompt(value)


def test_a_version_the_store_does_not_have_is_refused() -> None:
    with pytest.raises(ValueError, match="no version 9"):
        build_system_prompt(INSTRUCTIONS, version="9")


def test_the_record_names_the_version_rendered_and_its_content_hash() -> None:
    deck = prompt_deck()
    active = system_prompt(INSTRUCTIONS)
    v2 = system_prompt(INSTRUCTIONS, version="v2")

    assert active.text == build_system_prompt(INSTRUCTIONS)
    assert active.record == PromptRecord(
        name=PROMPT_NAME, version=1, sha256=deck.get(PROMPT_NAME, 1).sha256
    )
    assert v2.record == PromptRecord(
        name=PROMPT_NAME, version=2, sha256=deck.get(PROMPT_NAME, 2).sha256
    )
    assert active.record.sha256 != v2.record.sha256
    assert resolve_prompt("active") == active.record
    assert resolve_prompt("v2") == v2.record


def test_the_record_hash_is_the_templates_so_it_does_not_follow_the_tools() -> None:
    plain = system_prompt(INSTRUCTIONS, {"get_referral"})
    knowledge = system_prompt(INSTRUCTIONS, {"get_referral", "search_knowledge", "get_runbook"})

    assert plain.text != knowledge.text
    assert plain.record == knowledge.record


def test_runs_recorded_before_promptdeck_map_to_its_versions_without_a_hash() -> None:
    assert PromptRecord.legacy("v2") == PromptRecord(name=PROMPT_NAME, version=2, sha256=None)
    with pytest.raises(ValueError, match="v7"):
        PromptRecord.legacy("v7")


def test_the_label_shows_name_version_and_a_short_hash() -> None:
    record = resolve_prompt("v1")
    assert record.sha256 is not None
    assert record.label == f"{PROMPT_NAME}@1 sha256 {record.sha256[:12]}"
    assert PromptRecord.legacy("v1").label == f"{PROMPT_NAME}@1"


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("knowledge", [False, True])
def test_rendering_through_promptdeck_reproduces_the_prompt_byte_for_byte(
    version: str, knowledge: bool
) -> None:
    instructions = (GOLDEN / "server_instructions.txt").read_text(encoding="utf-8")
    tools = {"get_referral"} | ({"search_knowledge", "get_runbook"} if knowledge else set())
    suffix = "_knowledge" if knowledge else ""
    expected = (GOLDEN / f"diagnosis_{version}{suffix}.txt").read_text(encoding="utf-8")

    assert build_system_prompt(instructions, tools, version=version) == expected


def test_the_committed_mirror_is_the_store_and_v1_is_active() -> None:
    deck = prompt_deck()

    assert deck.export_check(MIRROR) == []
    assert deck.verify() == []
    assert deck.get(PROMPT_NAME).version == resolve_prompt(PROMPT_VERSION).version == 1


def test_a_candidate_version_is_rendered_as_given_for_the_eval_gate() -> None:
    # promptdeck's gate hands the suite a version that is not in the agent's store (PD-GATE-1).
    v1 = prompt_deck().get(PROMPT_NAME, 1)
    body = v1.body + "\nCandidate marker sentence.\n"
    candidate = replace(v1, version=3, body=body, sha256=hashlib.sha256(body.encode()).hexdigest())

    rendered = system_prompt(INSTRUCTIONS, version=candidate)

    assert rendered.text.endswith("Candidate marker sentence.\n")
    assert rendered.record == PromptRecord(name=PROMPT_NAME, version=3, sha256=candidate.sha256)


def test_a_candidate_of_another_prompt_is_refused() -> None:
    other = replace(prompt_deck().get(PROMPT_NAME, 1), name="sr-agent/other")
    with pytest.raises(ValueError, match="sr-agent/other"):
        system_prompt(INSTRUCTIONS, version=other)
