"""Ingest a folder of PDFs into `knowledge.document_chunk` (DESIGN.md section 7.3).

The folder is the whole set: a document whose file has gone is deleted. Idempotent, like
`sr-ingest` for tickets and runbooks: only new or changed chunks are embedded. A chunk is
whole sentences from one page, at most `max_chars` (a longer sentence stands alone), so a
search result can name the page. Patient identifiers are masked before a chunk exists.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import psycopg

from sr_mcp.knowledge.embedder import Embedder
from sr_mcp.knowledge.ingest import IngestCounts, vector_literal
from sr_mcp.knowledge.pdf import Pdf, PdfError, read_pdf
from sr_mcp.masking import scrub_text

DOCUMENTS_DIR = Path(__file__).parent / "documents"
MAX_CHARS = 400  # measured: smaller chunks rank the right page first more often

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class DocumentChunk:
    id: str
    document_id: str
    chunk_no: int
    page_no: int
    title: str
    text: str

    def content_hash(self, embedder: str) -> str:
        payload = json.dumps([embedder, self.title, self.text, self.page_no])
        return hashlib.sha256(payload.encode()).hexdigest()


def document_id(path: Path) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-")
    if not slug:
        raise PdfError(f"{path.name}: the file name needs letters or digits (a-z, 0-9)")
    return slug


def _pieces(page: str, max_chars: int) -> list[str]:
    pieces: list[str] = []
    for sentence in _SENTENCE_END.split(" ".join(page.split())):
        if not sentence:
            continue
        if pieces and len(pieces[-1]) + 1 + len(sentence) <= max_chars:
            pieces[-1] += " " + sentence
        else:
            pieces.append(sentence)
    return pieces


def document_chunks(doc_id: str, pdf: Pdf, *, max_chars: int = MAX_CHARS) -> list[DocumentChunk]:
    title, _ = scrub_text(pdf.title)
    chunks: list[DocumentChunk] = []
    for page_no, page in enumerate(pdf.pages, start=1):
        # Mask the joined page, so an identifier broken over two lines is still seen.
        text, _ = scrub_text(" ".join(page.split()))
        for piece in _pieces(text, max_chars):
            n = len(chunks)
            chunks.append(DocumentChunk(f"{doc_id}#{n}", doc_id, n, page_no, title, piece))
    return chunks


def _read_folder(directory: Path) -> dict[str, tuple[Path, Pdf]]:
    """Every PDF, read before anything is written: one bad file changes nothing."""
    documents: dict[str, tuple[Path, Pdf]] = {}
    for path in sorted(directory.glob("*.pdf")):
        doc_id = document_id(path)
        if doc_id in documents:
            raise PdfError(f"{path.name} and {documents[doc_id][0].name} have the same id")
        documents[doc_id] = (path, read_pdf(path))
    if not documents:
        raise PdfError(f"no PDF files in {directory}")
    return documents


def ingest_documents(
    conn: psycopg.Connection,
    embedder: Embedder,
    directory: Path = DOCUMENTS_DIR,
    *,
    max_chars: int = MAX_CHARS,
    now: datetime | None = None,
    batch_size: int = 64,
) -> IngestCounts:
    documents = _read_folder(directory)
    chunks = [
        chunk
        for doc_id, (_, pdf) in documents.items()
        for chunk in document_chunks(doc_id, pdf, max_chars=max_chars)
    ]
    existing: dict[str, str] = {
        row[0]: row[1]
        for row in conn.execute("SELECT id, content_hash FROM knowledge.document_chunk")
    }
    todo = [c for c in chunks if existing.get(c.id) != c.content_hash(embedder.name)]
    vectors: list[list[float]] = []
    for start in range(0, len(todo), batch_size):
        batch = todo[start : start + batch_size]
        vectors += embedder.embed_documents([f"{c.title}\n{c.text}" for c in batch])
    gone = sorted(set(existing) - {c.id for c in chunks})
    stamp = now or datetime.now(UTC)
    with conn.transaction():
        for doc_id, (path, pdf) in documents.items():
            title, _ = scrub_text(pdf.title)
            conn.execute(
                """
                INSERT INTO knowledge.document (id, title, filename, page_count, ingested_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title, filename = EXCLUDED.filename,
                    page_count = EXCLUDED.page_count, ingested_at = EXCLUDED.ingested_at
                WHERE (document.title, document.filename, document.page_count)
                    IS DISTINCT FROM (EXCLUDED.title, EXCLUDED.filename, EXCLUDED.page_count)
                """,
                (doc_id, title, path.name, len(pdf.pages), stamp),
            )
        if gone:
            conn.execute("DELETE FROM knowledge.document_chunk WHERE id = ANY(%s)", (gone,))
        for chunk, vector in zip(todo, vectors, strict=True):
            conn.execute(
                """
                INSERT INTO knowledge.document_chunk (
                    id, document_id, chunk_no, page_no, title, text, content_hash, embedder,
                    embedding, ingested_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s)
                ON CONFLICT (id) DO UPDATE SET
                    page_no = EXCLUDED.page_no, title = EXCLUDED.title, text = EXCLUDED.text,
                    content_hash = EXCLUDED.content_hash, embedder = EXCLUDED.embedder,
                    embedding = EXCLUDED.embedding, ingested_at = EXCLUDED.ingested_at
                """,
                (
                    chunk.id,
                    chunk.document_id,
                    chunk.chunk_no,
                    chunk.page_no,
                    chunk.title,
                    chunk.text,
                    chunk.content_hash(embedder.name),
                    embedder.name,
                    vector_literal(vector),
                    stamp,
                ),
            )
        conn.execute("DELETE FROM knowledge.document WHERE NOT id = ANY(%s)", (list(documents),))
    updated = sum(1 for c in todo if c.id in existing)
    return IngestCounts(
        inserted=len(todo) - updated,
        updated=updated,
        unchanged=len(chunks) - len(todo),
        deleted=len(gone),
    )
