"""GET /documents/search, and keeping that tool away from the diagnosis agent."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi.testclient import TestClient
from mcp import Client

from sr_agent.api import create_app
from sr_agent.audit import MemoryAudit
from sr_agent.loop import run_agent
from sr_agent.testing import FakeModel, FakeToolbox, answer, reply, tool_use
from sr_agent.toolbox import McpToolbox, ToolOutcome, ToolsUnavailable, open_toolbox
from sr_mcp.adapters.base import DocumentHit
from sr_mcp.server import create_server
from sr_mcp.testing import FakeKnowledge, fake_deps

HIT = DocumentHit(
    chunk_id="attachments#0",
    document_id="attachments",
    title="Attachment Policy",
    filename="attachments.pdf",
    page_no=1,
    text="The limit is 15 MB.",
    score=0.03,
)


@asynccontextmanager
async def in_process(url: str, token: str) -> AsyncIterator[McpToolbox]:
    server = create_server(fake_deps(knowledge=FakeKnowledge(documents=[HIT])))
    async with open_toolbox(Client(server)) as toolbox:
        yield toolbox


def client_with(connect: Any = in_process, api_token: str | None = None) -> TestClient:
    def no_model() -> Any:
        raise AssertionError("searching documents must not call a model")

    app = create_app(
        model_for=no_model,
        connect=connect,
        audit=MemoryAudit(),
        mcp_url="http://mcp",
        mcp_token="m" * 40,
        api_token=api_token,
    )
    return TestClient(app)


def test_a_search_returns_the_hits_without_a_model() -> None:
    response = client_with().get("/documents/search", params={"q": "size limit"})

    assert response.status_code == 200
    assert response.json() == {"hits": [HIT.model_dump()], "truncated": False}


def test_the_search_needs_the_token() -> None:
    client = client_with(api_token="api-" + "t" * 40)

    assert client.get("/documents/search", params={"q": "size"}).status_code == 401


def test_the_query_and_top_k_are_validated() -> None:
    client = client_with()

    for query in ("", "?q=ab", "?q=" + "x" * 501, "?q=size&top_k=6"):
        assert client.get("/documents/search" + query).status_code == 422


def test_an_unreachable_server_is_a_503() -> None:
    @asynccontextmanager
    async def down(url: str, token: str) -> AsyncIterator[McpToolbox]:
        raise ToolsUnavailable("cannot reach the MCP server")
        yield

    response = client_with(down).get("/documents/search", params={"q": "size"})

    assert response.status_code == 503
    assert "cannot reach" in response.json()["detail"]


def test_a_failing_tool_is_a_503_without_its_internals() -> None:
    @asynccontextmanager
    async def broken(url: str, token: str) -> AsyncIterator[Any]:
        yield FakeToolbox(
            {"search_documents": lambda a: ToolOutcome(text="secret-host down", is_error=True)}
        )

    response = client_with(broken).get("/documents/search", params={"q": "size"})

    assert response.status_code == 503
    assert "secret-host" not in response.text


def test_the_diagnosis_agent_neither_sees_nor_can_call_the_document_search() -> None:
    tools = FakeToolbox(
        {
            "get_referral": lambda a: ToolOutcome(text="{}"),
            "search_documents": lambda a: ToolOutcome(text="{}"),
        }
    )
    model = FakeModel(reply(tool_use("search_documents", query="size")), answer())

    result = asyncio.run(run_agent("Anything wrong?", model=model, toolbox=tools))

    assert [t["name"] for t in model.requests[0].tools] == ["get_referral"]
    assert tools.calls == []
    assert result.tool_calls[0].is_error
