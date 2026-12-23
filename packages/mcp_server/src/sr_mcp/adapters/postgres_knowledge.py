"""KnowledgeSearch over Postgres: hybrid search over chunks, and runbooks (DESIGN.md 7.3)."""

from __future__ import annotations

from typing import Any, LiteralString

from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from sr_mcp.adapters.base import DocumentHit, KnowledgeHit, RunbookPage, RunbookSummary
from sr_mcp.knowledge.embedder import Embedder
from sr_mcp.knowledge.ingest import vector_literal
from sr_mcp.knowledge.search import (
    CANDIDATES,
    DOCUMENT_HITS_SQL,
    DOCUMENT_KEYWORD_SQL,
    DOCUMENT_VECTOR_SQL,
    HITS_SQL,
    KEYWORD_SQL,
    VECTOR_SQL,
    SearchMode,
    fuse,
    keyword_query,
)


class PostgresKnowledge:
    def __init__(
        self, url: str, *, embedder: Embedder | None = None, max_connections: int = 2
    ) -> None:
        """Without an embedder, search is keyword only."""
        self._embedder = embedder
        self._pool: ConnectionPool[Connection[DictRow]] = ConnectionPool(
            url,
            connection_class=Connection[DictRow],
            min_size=1,
            max_size=max_connections,
            kwargs={"autocommit": True, "options": "-c timezone=UTC", "row_factory": dict_row},
            open=True,
        )

    def close(self) -> None:
        self._pool.close()

    def search(
        self,
        query: str,
        *,
        error_code: str | None,
        top_k: int,
        mode: SearchMode = "hybrid",
    ) -> list[KnowledgeHit]:
        found = self._ranked(
            query,
            mode,
            top_k,
            vector_sql=VECTOR_SQL,
            keyword_sql=KEYWORD_SQL,
            hits_sql=HITS_SQL,
            filters={"code": error_code},
        )
        return [KnowledgeHit(**row) for row in found]

    def search_documents(
        self, query: str, *, top_k: int, mode: SearchMode | None = None
    ) -> list[DocumentHit]:
        """By meaning alone, unlike `search`: on the policies the keyword list made the fused
        ranking worse (DESIGN.md 7.3). Without an embedder, by keyword."""
        if mode is None:
            mode = "keyword" if self._embedder is None else "vector"
        found = self._ranked(
            query,
            mode,
            top_k,
            vector_sql=DOCUMENT_VECTOR_SQL,
            keyword_sql=DOCUMENT_KEYWORD_SQL,
            hits_sql=DOCUMENT_HITS_SQL,
            filters={},
        )
        return [DocumentHit(**row) for row in found]

    def _ranked(
        self,
        query: str,
        mode: SearchMode,
        top_k: int,
        *,
        vector_sql: LiteralString,
        keyword_sql: LiteralString,
        hits_sql: LiteralString,
        filters: dict[str, str | None],
    ) -> list[dict[str, Any]]:
        """The `top_k` rows of `hits_sql` for the fused ranking, best first, each with its
        `score`."""
        rankings: list[list[str]] = []
        with self._pool.connection() as conn:
            if mode in ("hybrid", "vector") and self._embedder is not None:
                vector = vector_literal(self._embedder.embed_query(query))
                rows = conn.execute(
                    vector_sql,
                    {
                        **filters,
                        "embedder": self._embedder.name,
                        "vector": vector,
                        "limit": CANDIDATES,
                    },
                ).fetchall()
                rankings.append([r["id"] for r in rows])
            words = keyword_query(query)
            if mode in ("hybrid", "keyword") and words:
                rows = conn.execute(
                    keyword_sql, {**filters, "query": words, "limit": CANDIDATES}
                ).fetchall()
                rankings.append([r["id"] for r in rows])
            ranked = fuse(rankings)[:top_k]
            if not ranked:
                return []
            found = {
                r["chunk_id"]: r
                for r in conn.execute(hits_sql, {"ids": [c for c, _ in ranked]}).fetchall()
            }
        return [{**found[chunk_id], "score": round(score, 5)} for chunk_id, score in ranked]

    def list_runbooks(self) -> list[RunbookSummary]:
        with self._pool.connection() as conn:
            rows = conn.execute(
                "SELECT slug, error_code, title FROM knowledge.runbook"
                " ORDER BY error_code IS NULL, error_code, slug"
            ).fetchall()
        return [RunbookSummary(**row) for row in rows]

    def runbook(self, key: str) -> RunbookPage | None:
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT slug, error_code, title, body_markdown, updated_at FROM knowledge.runbook"
                " WHERE error_code = %s OR slug = %s",
                (key, key),
            ).fetchone()
        return RunbookPage(**row) if row else None
