"""
DOCX resume text extraction using python-docx.

Extracts text from both standard paragraphs and tables (common in resume templates).
"""

from __future__ import annotations

from io import BytesIO
from docx import Document

from utils.pdf_parser import ParsedDocument


class DOCXParseError(Exception):
    """Raised when a DOCX file cannot be parsed or contains no extractable text."""


def extract_text_from_docx(file_bytes: bytes) -> ParsedDocument:
    """
    Extract cleaned text from DOCX bytes.

    Args:
        file_bytes: Raw bytes of the uploaded DOCX file.

    Returns:
        ParsedDocument with extracted text, estimated page count (1), and word count.

    Raises:
        DOCXParseError: If the file is empty, invalid, or contains no readable text.
    """
    if not file_bytes:
        raise DOCXParseError("The uploaded DOCX file is empty.")

    try:
        doc = Document(BytesIO(file_bytes))
    except Exception as exc:
        raise DOCXParseError(
            f"Could not open DOCX file. Ensure it is a valid .docx document ({exc})."
        ) from exc

    blocks: list[str] = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)

    # Many resume templates arrange contact info, skills, and dates in tables
    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                # Deduplicate merged adjacent cells while preserving order
                unique_cells = list(dict.fromkeys(row_cells))
                blocks.append(" | ".join(unique_cells))

    full_text = "\n".join(blocks).strip()
    if not full_text:
        raise DOCXParseError("No readable text was found in the uploaded DOCX file.")

    word_count = len(full_text.split())
    return ParsedDocument(text=full_text, page_count=1, word_count=word_count)
