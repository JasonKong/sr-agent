"""Hybrid search over the shipped policy documents, through the read-only role."""

from collections.abc import Iterator

import psycopg
import pytest

from sr_mcp.adapters.postgres_knowledge import PostgresKnowledge
from sr_mcp.knowledge.document_ingest import ingest_documents
from sr_mcp.knowledge.embedder import HashEmbedder

pytestmark = pytest.mark.integration


@pytest.fixture
def knowledge(migrated: psycopg.Connection, reader_url: str) -> Iterator[PostgresKnowledge]:
    ingest_documents(migrated, HashEmbedder())
    search = PostgresKnowledge(reader_url, embedder=HashEmbedder())
    yield search
    search.close()


def test_a_question_finds_the_page_that_answers_it(knowledge: PostgresKnowledge) -> None:
    hits = knowledge.search_documents("referral PDF must not exceed size limit MB", top_k=3)

    assert (hits[0].document_id, hits[0].page_no) == ("attachments", 1)
    assert hits[0].filename == "attachments.pdf"
    assert hits[0].title == "Attachment and File Size Policy"
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_without_an_embedder_the_search_is_by_keyword(
    migrated: psycopg.Connection, reader_url: str
) -> None:
    ingest_documents(migrated, HashEmbedder())
    search = PostgresKnowledge(reader_url)
    try:
        [hit, *_] = search.search_documents("privacy officer breach", top_k=2)
        assert hit.document_id == "privacy-retention"
        assert search.search_documents("zzzz qqqq", top_k=2) == []
    finally:
        search.close()


def test_no_documents_means_no_hits(migrated: psycopg.Connection, reader_url: str) -> None:
    search = PostgresKnowledge(reader_url, embedder=HashEmbedder())
    try:
        assert search.search_documents("anything at all", top_k=5) == []
    finally:
        search.close()


def test_with_an_embedder_the_search_is_by_meaning_alone(
    knowledge: PostgresKnowledge,
) -> None:
    query = "privacy officer breach"

    assert knowledge.search_documents(query, top_k=5) == knowledge.search_documents(
        query, top_k=5, mode="vector"
    )
