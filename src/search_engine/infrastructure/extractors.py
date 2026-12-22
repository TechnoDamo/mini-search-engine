"""Extract Unicode text from supported local formats."""

from io import BytesIO
from pathlib import Path

from docx import Document as WordDocument
from pypdf import PdfReader

from search_engine.domain.models import AppError


def extract(content: bytes, filename: str) -> tuple[str, str]:
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".txt":
            return content.decode("utf-8-sig"), "TXT"
        if suffix == ".pdf":
            return "\n".join(
                page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages
            ), "PDF"
        if suffix == ".docx":
            doc = WordDocument(BytesIO(content))
            return "\n".join(paragraph.text for paragraph in doc.paragraphs), "DOCX"
    except Exception as exc:
        raise AppError("unreadable_file", f"Cannot extract {suffix} text") from exc
    raise AppError("unsupported_format", "Upload TXT, PDF or DOCX")
