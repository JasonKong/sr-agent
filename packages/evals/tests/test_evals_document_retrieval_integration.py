"""The document retrieval experiment on a scratch database, with the real local embedder."""

import pytest

from sr_evals.document_retrieval import (
    load_document_queries,
    render_document_experiments,
    run_document_experiments,
)

pytestmark = pytest.mark.integration


def test_hybrid_search_finds_the_right_page() -> None:
    rows = run_document_experiments(load_document_queries(), chunk_sizes=(1200,))

    hybrid = next(r for r in rows if r.mode == "hybrid")
    print(render_document_experiments(rows))
    assert {r.mode for r in rows} == {"hybrid", "vector", "keyword"}
    assert hybrid.chunks == 16
    assert hybrid.score.hit_at_3 >= 0.8, hybrid.score.missed
