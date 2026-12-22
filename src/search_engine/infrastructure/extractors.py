"""Extract Unicode text from supported local formats (TXT, PDF, DOCX).

The extract function dispatches by file suffix. DOCX uses recursive table-cell
extraction; PDF uses pypdf (no OCR). Unrecognised or unreadable formats raise
AppError with a descriptive code.
"""

from collections.abc import Iterable
from io import BytesIO
from pathlib import Path

from docx import Document as WordDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from search_engine.domain.models import AppError


def _document_lines(blocks: Iterable[Paragraph | Table]) -> list[str]:
    lines = []
    for block in blocks:
        if isinstance(block, Paragraph):
            lines.append(block.text)
        else:
            for row in block.rows:
                cells = (
                    "\n".join(_document_lines(cell.iter_inner_content())) for cell in row.cells
                )
                lines.append(" | ".join(cells))
    return lines


def extract(content: bytes, filename: str) -> tuple[str, str]:
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".txt":
            return content.decode("utf-8-sig"), "TXT"
        if suffix == ".pdf":
            text = "\n".join(
                page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages
            )
            if not text.strip():
                raise AppError(
                    "no_extractable_text", "PDF has no extractable text; OCR is not supported"
                )
            return text, "PDF"
        if suffix == ".docx":
            doc = WordDocument(BytesIO(content))
            return "\n".join(_document_lines(doc.iter_inner_content())), "DOCX"
    except AppError:
        raise
    except Exception as exc:
        raise AppError("unreadable_file", f"Cannot extract {suffix} text") from exc
    raise AppError("unsupported_format", "Upload TXT, PDF or DOCX")
