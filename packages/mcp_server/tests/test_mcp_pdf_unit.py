"""Reading policy PDFs page by page, and the committed PDFs matching their source text."""

from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from sr_mcp.knowledge.pdf import PdfError, read_pdf

DOCUMENTS = Path(__file__).parents[1] / "src" / "sr_mcp" / "knowledge" / "documents"
PAGE_BREAK = "<!-- page -->"


def make_pdf(path: Path, pages: list[str], *, title: str | None = None) -> Path:
    canvas = Canvas(str(path))
    if title:
        canvas.setTitle(title)
    for text in pages:
        if text:
            canvas.drawString(72, 720, text)
        canvas.showPage()
    canvas.save()
    return path


def words(markdown: str) -> list[str]:
    return [w for w in markdown.split() if w not in ("#", "##")]


def test_pages_are_read_in_order_with_the_title(tmp_path: Path) -> None:
    pdf = read_pdf(make_pdf(tmp_path / "a.pdf", ["First page.", "Second page."], title="A title"))

    assert pdf.title == "A title"
    assert pdf.pages == ("First page.", "Second page.")


def test_a_pdf_without_a_title_is_named_after_its_file(tmp_path: Path) -> None:
    assert read_pdf(make_pdf(tmp_path / "leave-policy.pdf", ["Text."])).title == "Leave policy"


def test_a_pdf_with_no_text_is_refused(tmp_path: Path) -> None:
    with pytest.raises(PdfError, match="no text"):
        read_pdf(make_pdf(tmp_path / "scan.pdf", [""]))


def test_a_file_that_is_not_a_pdf_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"not a pdf")
    with pytest.raises(PdfError, match=r"broken\.pdf"):
        read_pdf(path)


def test_every_source_has_a_pdf_and_every_pdf_a_source() -> None:
    sources = {p.stem for p in DOCUMENTS.glob("*.md")}
    assert len(sources) >= 4
    assert {p.stem for p in DOCUMENTS.glob("*.pdf")} == sources


# The public-boundary scan reads the Markdown, not the PDFs, so the two must say the same.
@pytest.mark.parametrize("source", sorted(DOCUMENTS.glob("*.md")), ids=lambda p: p.stem)
def test_a_committed_pdf_says_what_its_source_says(source: Path) -> None:
    pdf = read_pdf(source.with_suffix(".pdf"))
    pages = source.read_text().split(PAGE_BREAK)

    assert len(pdf.pages) == len(pages)
    for extracted, markdown in zip(pdf.pages, pages, strict=True):
        assert extracted.split() == words(markdown)
