"""Scoring document retrieval, and the labelled questions matching the shipped PDFs."""

from collections import Counter

import pytest
from pydantic import ValidationError

from sr_evals.document_retrieval import (
    DocumentQuery,
    best_threshold,
    load_document_queries,
    score_documents,
)
from sr_mcp.adapters.base import DocumentHit
from sr_mcp.knowledge.document_ingest import DOCUMENTS_DIR
from sr_mcp.knowledge.pdf import read_pdf


def hit(document_id: str, page_no: int) -> DocumentHit:
    return DocumentHit(
        chunk_id=f"{document_id}#{page_no}",
        document_id=document_id,
        title="t",
        filename=f"{document_id}.pdf",
        page_no=page_no,
        text="x",
        score=0.1,
    )


def query(query_id: str, document_id: str = "a", page_no: int = 1) -> DocumentQuery:
    return DocumentQuery(
        query_id=query_id,
        kind="direct",
        text="q",
        document_id=document_id,
        page_no=page_no,
        answer="x",
    )


def test_the_right_page_of_the_right_document_counts() -> None:
    hits = {
        "1": [hit("a", 1)],
        "2": [hit("a", 2), hit("b", 1), hit("a", 1)],
        "3": [hit("b", 1)],
    }

    score = score_documents([query("1"), query("2"), query("3")], lambda q: hits[q.query_id])

    assert (score.hit_at_1, score.hit_at_3) == (1 / 3, 2 / 3)
    assert score.mrr == pytest.approx((1 + 1 / 3) / 3)
    assert score.missed == ["2", "3"]  # not first


def test_unanswerable_questions_are_not_ranked() -> None:
    nothing = DocumentQuery(query_id="u", kind="unanswerable", text="q")

    score = score_documents([query("1"), nothing], lambda q: [hit("a", 1)])

    assert score.queries == 1


def test_an_answerable_question_needs_its_target() -> None:
    with pytest.raises(ValidationError):
        DocumentQuery(query_id="x", kind="direct", text="q")
    with pytest.raises(ValidationError):
        DocumentQuery(query_id="x", kind="unanswerable", text="q", document_id="a", page_no=1)


def test_a_threshold_between_two_separate_groups_gets_everything_right() -> None:
    found = best_threshold(answerable=[0.8, 0.7], unanswerable=[0.5, 0.4])

    assert 0.5 < found.threshold <= 0.7
    assert (found.answerable_kept, found.unanswerable_rejected) == (2, 2)


def test_overlapping_groups_report_what_a_threshold_would_lose() -> None:
    found = best_threshold(answerable=[0.8, 0.6, 0.55], unanswerable=[0.7, 0.4])

    assert found.answerable_kept + found.unanswerable_rejected < 5


def test_every_label_names_text_on_that_page() -> None:
    queries = load_document_queries()

    for q in queries:
        if q.document_id is None:
            continue
        assert q.page_no is not None
        assert q.answer is not None
        page = read_pdf(DOCUMENTS_DIR / f"{q.document_id}.pdf").pages[q.page_no - 1]
        assert q.answer in " ".join(page.split()), q.query_id
    kinds = Counter(q.kind for q in queries)
    assert kinds["direct"] >= 10
    assert kinds["paraphrase"] >= 10
    assert kinds["unanswerable"] >= 6
    assert len({q.query_id for q in queries}) == len(queries)
