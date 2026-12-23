"""Text from a PDF, page by page. No OCR: a scanned PDF has no text and is refused."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class PdfError(Exception):
    """A PDF that cannot be ingested."""


@dataclass(frozen=True)
class Pdf:
    title: str
    pages: tuple[str, ...]


def read_pdf(path: Path) -> Pdf:
    try:
        reader = PdfReader(path)
        title = reader.metadata.title if reader.metadata else None
        pages = tuple((page.extract_text() or "").strip() for page in reader.pages)
    except PyPdfError as error:
        raise PdfError(f"{path.name}: not a readable PDF ({error})") from error
    if not any(pages):
        raise PdfError(f"{path.name}: no text in the PDF (is it a scan?)")
    # reportlab and others write placeholders such as "untitled" when no title is set.
    if not title or title.strip().lower() in ("untitled", "anonymous"):
        title = path.stem.replace("-", " ").replace("_", " ").capitalize()
    return Pdf(title=title.strip(), pages=pages)
