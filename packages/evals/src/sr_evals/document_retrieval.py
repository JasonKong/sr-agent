"""Retrieval over the policy documents: labelled questions on a scratch database
(DESIGN.md 7.3).

Each answerable question names the document and page that answer it, so a hit is relevant
when it comes from that page:

- **hit@1** and **hit@3**: the share of questions with that page first, or in the top three;
- **MRR**: the mean of 1 / rank of the first hit from that page (0 when not in the top five).

Some questions have no answer in any document. Search still returns the nearest passages
for them, so the experiment also asks whether the closest passage's cosine similarity
separates the two kinds: `best_threshold` is chosen and measured on the same questions, so
it is optimistic.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from pathlib import Path
from statistics import fmean
from typing import Literal, Self

import psycopg
from pydantic import BaseModel, model_validator

from sr_db.scratch import scratch_database
from sr_db.settings import DatabaseSettings
from sr_evals.dataset import DATASET_DIR
from sr_mcp.adapters.base import DocumentHit
from sr_mcp.adapters.postgres_knowledge import PostgresKnowledge
from sr_mcp.knowledge.document_ingest import ingest_documents
from sr_mcp.knowledge.embedder import Embedder, make_embedder
from sr_mcp.knowledge.ingest import vector_literal
from sr_mcp.knowledge.search import SearchMode
from sr_mcp.paths import project_root

RETRIEVAL_DOCS_V1 = DATASET_DIR / "retrieval_docs_v1.json"
MODES: tuple[SearchMode, ...] = ("hybrid", "vector", "keyword")
K = 5


class DocumentQuery(BaseModel):
    query_id: str
    kind: Literal["direct", "paraphrase", "unanswerable"]
    text: str
    document_id: str | None = None
    page_no: int | None = None
    answer: str | None = None  # words on that page that answer the question

    @model_validator(mode="after")
    def _target_matches_kind(self) -> Self:
        has_target = self.document_id is not None and self.page_no is not None
        if has_target == (self.kind == "unanswerable"):
            raise ValueError(f"{self.query_id}: only answerable questions name a page")
        return self


class DocumentScore(BaseModel):
    queries: int
    hit_at_1: float
    hit_at_3: float
    mrr: float
    by_kind: dict[str, float]  # hit@1 per kind
    missed: list[str]  # questions whose page was not first


class Threshold(BaseModel):
    threshold: float
    answerable: int
    answerable_kept: int
    unanswerable: int
    unanswerable_rejected: int


class DocumentExperimentRow(BaseModel):
    embedder: str
    chunk_chars: int
    chunks: int
    mode: SearchMode
    score: DocumentScore
    # The closest passage's cosine similarity per question; the same for every mode.
    similarity: dict[str, float]
    threshold: Threshold


class _File(BaseModel):
    version: str
    note: str
    queries: list[DocumentQuery]


def load_document_queries(path: Path = RETRIEVAL_DOCS_V1) -> list[DocumentQuery]:
    return _File.model_validate_json(path.read_text()).queries


def score_documents(
    queries: Sequence[DocumentQuery], search: Callable[[DocumentQuery], list[DocumentHit]]
) -> DocumentScore:
    """Scores over the answerable questions only."""
    ranks: list[tuple[DocumentQuery, int | None]] = []
    for query in queries:
        if query.kind == "unanswerable":
            continue
        target = (query.document_id, query.page_no)
        hits = search(query)[:K]
        rank = next(
            (n for n, h in enumerate(hits, start=1) if (h.document_id, h.page_no) == target), None
        )
        ranks.append((query, rank))
    kinds = sorted({q.kind for q, _ in ranks})
    return DocumentScore(
        queries=len(ranks),
        hit_at_1=fmean(rank == 1 for _, rank in ranks),
        hit_at_3=fmean(rank is not None and rank <= 3 for _, rank in ranks),
        mrr=fmean(1 / rank if rank else 0.0 for _, rank in ranks),
        by_kind={k: fmean(r == 1 for q, r in ranks if q.kind == k) for k in kinds},
        missed=[q.query_id for q, rank in ranks if rank != 1],
    )


def best_threshold(*, answerable: Sequence[float], unanswerable: Sequence[float]) -> Threshold:
    """The similarity cut that best keeps answerable and rejects unanswerable questions,
    counting each group equally. A question is kept when its similarity reaches the cut."""
    values = sorted({*answerable, *unanswerable})
    cuts = [values[0], *((a + b) / 2 for a, b in itertools.pairwise(values))]

    def measure(cut: float) -> Threshold:
        return Threshold(
            threshold=round(cut, 4),
            answerable=len(answerable),
            answerable_kept=sum(s >= cut for s in answerable),
            unanswerable=len(unanswerable),
            unanswerable_rejected=sum(s < cut for s in unanswerable),
        )

    return max(
        (measure(c) for c in cuts),
        key=lambda t: t.answerable_kept / t.answerable + t.unanswerable_rejected / t.unanswerable,
    )


_CLOSEST_SQL = """
SELECT 1 - (embedding <=> %(vector)s::vector) FROM knowledge.document_chunk
ORDER BY embedding <=> %(vector)s::vector LIMIT 1
"""


def _similarities(
    conn: psycopg.Connection, embedder: Embedder, queries: Sequence[DocumentQuery]
) -> dict[str, float]:
    found = {}
    for query in queries:
        vector = vector_literal(embedder.embed_query(query.text))
        row = conn.execute(_CLOSEST_SQL, {"vector": vector}).fetchone()
        assert row is not None
        found[query.query_id] = round(float(row[0]), 4)
    return found


def _searcher(
    knowledge: PostgresKnowledge, mode: SearchMode
) -> Callable[[DocumentQuery], list[DocumentHit]]:
    def search(query: DocumentQuery) -> list[DocumentHit]:
        return knowledge.search_documents(query.text, top_k=K, mode=mode)

    return search


def run_document_experiments(
    queries: Sequence[DocumentQuery],
    *,
    embedders: Sequence[str] = ("bge-small",),
    chunk_sizes: Sequence[int] = (1200, 400),
    admin_url: str | None = None,
    model_dir: Path | None = None,
) -> list[DocumentExperimentRow]:
    root = project_root()
    admin = admin_url or DatabaseSettings(_env_file=root / ".env").url
    models = model_dir or root / "var" / "models"
    rows: list[DocumentExperimentRow] = []
    for name in embedders:
        embedder = make_embedder(name, cache_dir=models)
        for chunk_chars in chunk_sizes:
            with scratch_database(admin) as url:
                with psycopg.connect(url, autocommit=True) as conn:
                    counts = ingest_documents(conn, embedder, max_chars=chunk_chars)
                    similarity = _similarities(conn, embedder, queries)
                threshold = best_threshold(
                    answerable=[
                        similarity[q.query_id] for q in queries if q.kind != "unanswerable"
                    ],
                    unanswerable=[
                        similarity[q.query_id] for q in queries if q.kind == "unanswerable"
                    ],
                )
                knowledge = PostgresKnowledge(url, embedder=embedder)
                try:
                    for mode in MODES:
                        score = score_documents(queries, _searcher(knowledge, mode))
                        rows.append(
                            DocumentExperimentRow(
                                embedder=embedder.name,
                                chunk_chars=chunk_chars,
                                chunks=counts.inserted,
                                mode=mode,
                                score=score,
                                similarity=similarity,
                                threshold=threshold,
                            )
                        )
                finally:
                    knowledge.close()
    return rows


def render_document_experiments(rows: Sequence[DocumentExperimentRow]) -> str:
    lines = [
        "| Embedder | Chunk size | Chunks | Mode | hit@1 | hit@3 | MRR | direct@1 | paraphrase@1 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {r.embedder} | {r.chunk_chars} | {r.chunks} | {r.mode} | {r.score.hit_at_1:.3f} | "
        f"{r.score.hit_at_3:.3f} | {r.score.mrr:.3f} | {r.score.by_kind.get('direct', 0):.3f} | "
        f"{r.score.by_kind.get('paraphrase', 0):.3f} |"
        for r in rows
    ]
    lines += [
        "",
        "Closest-passage similarity, and the best single threshold (chosen on these questions):",
        "",
        "| Embedder | Chunk size | Threshold | Answerable kept | Unanswerable rejected |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        if r.mode != MODES[0]:
            continue
        t = r.threshold
        lines.append(
            f"| {r.embedder} | {r.chunk_chars} | {t.threshold:.3f} | "
            f"{t.answerable_kept}/{t.answerable} | {t.unanswerable_rejected}/{t.unanswerable} |"
        )
    return "\n".join(lines) + "\n"
