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
    with pytest.raises(AppError, match="OCR is not supported"):
        extract(stream.getvalue(), "empty.pdf")


def test_invalid_formats_and_encoding():
    with pytest.raises(AppError, match="Upload TXT"):
        extract(b"word", "x.html")
    with pytest.raises(AppError, match="Cannot extract"):
        extract(b"\xff", "x.txt")
    with pytest.raises(AppError, match="Cannot extract"):
        extract(b"invalid", "x.docx")


def test_pdf_with_real_text_layer():
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 10 50 Td (Python testing) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(content)
    stream = BytesIO()
    writer.write(stream)
    text, format = extract(stream.getvalue(), "text.pdf")
    assert format == "PDF" and "Python testing" in text


def test_docx_table_preserves_text():
    document = Document()
    document.add_paragraph("Before")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Left"
    table.cell(0, 1).text = "Right"
    document.add_paragraph("After")
    stream = BytesIO()
    document.save(stream)
    assert extract(stream.getvalue(), "table.docx")[0] == "Before\nLeft | Right\nAfter"


def test_docx_nested_table_preserves_text():
    document = Document()
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Outer"
    nested = table.cell(0, 0).add_table(rows=1, cols=1)
    nested.cell(0, 0).text = "Inner"
    document.add_paragraph("After")
    stream = BytesIO()
    document.save(stream)
    text = extract(stream.getvalue(), "nested.docx")[0]
    assert "Outer\nInner" in text
    assert text.index("Inner") < text.index("After")
