"""sr-ingest documents: PDFs chunked by page, masked, embedded once, kept in step."""

from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest
from psycopg import errors
from reportlab.pdfgen.canvas import Canvas

from sr_mcp.knowledge.cli import main
from sr_mcp.knowledge.document_ingest import DOCUMENTS_DIR, ingest_documents
from sr_mcp.knowledge.embedder import HashEmbedder
from sr_mcp.knowledge.ingest import IngestCounts
from sr_mcp.knowledge.pdf import PdfError

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def make_pdf(path: Path, pages: list[list[str]]) -> Path:
    canvas = Canvas(str(path))
    for lines in pages:
        for n, line in enumerate(lines):
            canvas.drawString(72, 720 - 20 * n, line)
        canvas.showPage()
    canvas.save()
    return path


def run(conn: psycopg.Connection, directory: Path, max_chars: int = 1200) -> IngestCounts:
    return ingest_documents(conn, HashEmbedder(), directory, max_chars=max_chars, now=NOW)


def rows(conn: psycopg.Connection) -> list[tuple[str, int, str]]:
    return conn.execute(
        "SELECT id, page_no, text FROM knowledge.document_chunk ORDER BY document_id, chunk_no"
    ).fetchall()


def test_chunks_keep_their_page_and_never_cross_one(
    migrated: psycopg.Connection, tmp_path: Path
) -> None:
    make_pdf(tmp_path / "leave.pdf", [["One. Two."], ["Three."]])

    assert run(migrated, tmp_path).inserted == 2
    assert rows(migrated) == [("leave#0", 1, "One. Two."), ("leave#1", 2, "Three.")]
    document = migrated.execute(
        "SELECT id, title, filename, page_count FROM knowledge.document"
    ).fetchall()
    assert document == [("leave", "Leave", "leave.pdf", 2)]


def test_a_long_page_is_split_between_sentences(
    migrated: psycopg.Connection, tmp_path: Path
) -> None:
    make_pdf(tmp_path / "a.pdf", [["Alpha beta gamma. Delta epsilon.", "Zeta eta theta."]])

    run(migrated, tmp_path, max_chars=35)

    assert [r[2] for r in rows(migrated)] == [
        "Alpha beta gamma. Delta epsilon.",
        "Zeta eta theta.",
    ]


def test_a_second_run_changes_nothing_and_removed_files_are_removed(
    migrated: psycopg.Connection, tmp_path: Path
) -> None:
    make_pdf(tmp_path / "a.pdf", [["Kept."]])
    gone = make_pdf(tmp_path / "b.pdf", [["Removed."]])
    run(migrated, tmp_path)

    assert run(migrated, tmp_path) == IngestCounts(0, 0, 2, 0)

    gone.unlink()
    make_pdf(tmp_path / "a.pdf", [["Changed."]])
    assert run(migrated, tmp_path) == IngestCounts(0, 1, 0, 1)
    assert rows(migrated) == [("a#0", 1, "Changed.")]
    assert migrated.execute("SELECT id FROM knowledge.document").fetchall() == [("a",)]


def test_patient_identifiers_are_masked(migrated: psycopg.Connection, tmp_path: Path) -> None:
    make_pdf(tmp_path / "a.pdf", [["Patient SIM1234 born 01-02-1980."]])

    run(migrated, tmp_path)

    [(_, _, text)] = rows(migrated)
    assert "SIM1234" not in text
    assert "01-02-1980" not in text


def test_an_empty_directory_deletes_nothing(migrated: psycopg.Connection, tmp_path: Path) -> None:
    make_pdf(tmp_path / "a.pdf", [["Kept."]])
    run(migrated, tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()

    with pytest.raises(PdfError, match="no PDF"):
        run(migrated, empty)
    assert len(rows(migrated)) == 1


def test_the_shipped_documents_ingest(migrated: psycopg.Connection) -> None:
    counts = run(migrated, DOCUMENTS_DIR)

    assert counts.inserted >= 8  # four documents of two pages
    assert any("15 MB" in r[2] for r in rows(migrated))


def test_the_reader_role_can_search_but_not_write(
    migrated: psycopg.Connection, reader_url: str
) -> None:
    with psycopg.connect(reader_url, autocommit=True) as reader:
        reader.execute("SELECT * FROM knowledge.document").fetchall()
        reader.execute("SELECT * FROM knowledge.document_chunk").fetchall()
        with pytest.raises(errors.InsufficientPrivilege):
            reader.execute("DELETE FROM knowledge.document")


def test_the_cli_ingests_a_folder(
    migrated_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_pdf(tmp_path / "a.pdf", [["Text."]])
    monkeypatch.setenv("DATABASE_URL", migrated_url)

    args = ["documents", "--embedder", "hash", "--dir", str(tmp_path)]
    assert main(args) == 0
    assert "1 inserted" in capsys.readouterr().out

    (tmp_path / "a.pdf").write_bytes(b"not a pdf")
    assert main(args) == 1
    assert "a.pdf" in capsys.readouterr().err


def test_shipped_documents_are_cut_into_small_chunks(migrated: psycopg.Connection) -> None:
    ingest_documents(migrated, HashEmbedder(), now=NOW)

    longest = max(len(r[2]) for r in rows(migrated))
    assert longest <= 400
