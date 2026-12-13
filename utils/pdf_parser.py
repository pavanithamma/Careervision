"""
PDF resume text extraction using PyMuPDF (fitz).
"""

from __future__ import annotations

from dataclasses import dataclass
import pymupdf


class PDFParseError(Exception):
    """Raised when a PDF file cannot be parsed or contains no extractable text."""


@dataclass
class ParsedDocument:
    text: str
    page_count: int
    word_count: int


def extract_text_from_pdf(file_bytes: bytes) -> ParsedDocument:
    """
    Extract cleaned text from PDF bytes.

    Args:
        file_bytes: Raw bytes of the uploaded PDF file.

    Returns:
        ParsedDocument with extracted text, page count, and word count.

    Raises:
        PDFParseError: If the file is empty, encrypted, corrupted, or scanned without text.
    """
    if not file_bytes:
        raise PDFParseError("The uploaded PDF file is empty.")

    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFParseError(f"Could not open PDF file. It may be corrupted or invalid ({exc}).") from exc

    try:
        if doc.is_encrypted:
            raise PDFParseError("The uploaded PDF is password-protected. Please upload an unencrypted PDF.")

        pages_text = []
        for page in doc:
            page_text = page.get_text("text") or ""
            if page_text.strip():
                pages_text.append(page_text.strip())

        page_count = len(doc)
    finally:
        doc.close()

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        raise PDFParseError(
            "No extractable text was found in this PDF. It may be a scanned image; please upload a text-based PDF or DOCX."
        )

    word_count = len(full_text.split())
    return ParsedDocument(text=full_text, page_count=page_count, word_count=word_count)
