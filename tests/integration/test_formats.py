from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfWriter

from search_engine.domain.models import AppError
from search_engine.infrastructure.extractors import extract


def test_docx_extraction():
    document = Document()
    document.add_paragraph("Unicode: café Python")
    stream = BytesIO()
    document.save(stream)
    assert extract(stream.getvalue(), "example.docx") == ("Unicode: café Python", "DOCX")


def test_text_pdf_without_ocr():
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    stream = BytesIO()
    writer.write(stream)
    assert extract(stream.getvalue(), "empty.pdf") == ("", "PDF")


def test_invalid_formats_and_encoding():
    with pytest.raises(AppError, match="Upload TXT"):
        extract(b"word", "x.html")
    with pytest.raises(AppError, match="Cannot extract"):
        extract(b"\xff", "x.txt")
    with pytest.raises(AppError, match="Cannot extract"):
        extract(b"invalid", "x.docx")
