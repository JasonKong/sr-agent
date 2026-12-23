"""Render the fictional policy documents to PDF: `uv run python scripts/build_policy_pdfs.py`.

The Markdown beside each PDF is its source. Only `#`, `##`, paragraphs and `<!-- page -->`
are understood. Output is byte-for-byte repeatable.
"""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Flowable, PageBreak, Paragraph, SimpleDocTemplate

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = ROOT / "packages/mcp_server/src/sr_mcp/knowledge/documents"


def build(source: Path) -> Path:
    styles = getSampleStyleSheet()
    story: list[Flowable] = []
    title = source.stem
    for block in source.read_text().split("\n\n"):
        block = " ".join(block.split())
        if block == "<!-- page -->":
            story.append(PageBreak())
        elif block.startswith("## "):
            story.append(Paragraph(escape(block[3:]), styles["Heading2"]))
        elif block.startswith("# "):
            title = block[2:]
            story.append(Paragraph(escape(title), styles["Title"]))
        elif block:
            story.append(Paragraph(escape(block), styles["BodyText"]))
    target = source.with_suffix(".pdf")
    SimpleDocTemplate(str(target), title=title, invariant=1).build(story)
    return target


if __name__ == "__main__":
    for source in sorted(DOCUMENTS.glob("*.md")):
        print(build(source).relative_to(ROOT))
