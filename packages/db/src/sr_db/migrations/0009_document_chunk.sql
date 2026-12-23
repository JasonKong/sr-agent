-- Policy documents (PDF) and their chunks for retrieval (DESIGN.md section 7.3).
--
-- Written by `sr-ingest documents`, which masks patient identifiers before anything is
-- embedded or stored. A chunk never crosses a page, so `page_no` names where its text is.
-- Kept apart from `knowledge_chunk`, which the diagnosis agent searches.
CREATE TABLE knowledge.document (
    id            text PRIMARY KEY CHECK (id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    title         text NOT NULL,
    filename      text NOT NULL,
    page_count    integer NOT NULL CHECK (page_count >= 1),
    ingested_at   timestamptz NOT NULL
);

CREATE TABLE knowledge.document_chunk (
    id            text PRIMARY KEY,
    document_id   text NOT NULL REFERENCES knowledge.document (id) ON DELETE CASCADE,
    chunk_no      integer NOT NULL CHECK (chunk_no >= 0),
    page_no       integer NOT NULL CHECK (page_no >= 1),
    text          text NOT NULL,
    title         text NOT NULL,
    content_hash  text NOT NULL,
    embedder      text NOT NULL,
    embedding     vector(384) NOT NULL,
    tsv           tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || text)) STORED,
    ingested_at   timestamptz NOT NULL,
    UNIQUE (document_id, chunk_no)
);
CREATE INDEX ON knowledge.document_chunk USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON knowledge.document_chunk USING gin (tsv);

GRANT SELECT ON knowledge.document, knowledge.document_chunk TO sr_reader;
