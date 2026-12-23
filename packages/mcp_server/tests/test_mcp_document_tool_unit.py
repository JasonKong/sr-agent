"""search_documents over fake knowledge (no database)."""

import asyncio
from typing import Any

from mcp import Client

from sr_mcp.adapters.base import DocumentHit
from sr_mcp.server import create_server
from sr_mcp.testing import FakeKnowledge, fake_deps

HITS = [
    DocumentHit(
        chunk_id=f"attachments#{n}",
        document_id="attachments",
        title="Attachment Policy",
        filename="attachments.pdf",
        page_no=n + 1,
        text=f"Patient SIM00{n}0. The limit is 15 MB.",
        score=1 / (n + 1),
    )
    for n in range(7)
]


def call(arguments: dict[str, Any]) -> Any:
    server = create_server(fake_deps(knowledge=FakeKnowledge(documents=HITS)))

    async def run() -> Any:
        async with Client(server) as client:
            return await client.call_tool("search_documents", arguments)

    return asyncio.run(run())


def test_hits_name_their_document_and_page() -> None:
    hits = call({"query": "size limit", "top_k": 2}).structured_content["hits"]

    assert [(h["filename"], h["page_no"]) for h in hits] == [
        ("attachments.pdf", 1),
        ("attachments.pdf", 2),
    ]


def test_hits_are_scrubbed() -> None:
    result = call({"query": "size limit"})

    assert len(result.structured_content["hits"]) == 5
    assert "SIM0000" not in str(result.structured_content)


def test_the_arguments_are_bounded() -> None:
    assert call({"query": "size", "top_k": 6}).is_error
    assert call({"query": "ab"}).is_error
