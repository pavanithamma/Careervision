"""
Resume Analyzer module.

Orchestrates PDF/DOCX text extraction, section segmentation (education,
experience, projects, certifications), and canonical skill identification.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

from utils.docx_parser import DOCXParseError, extract_text_from_docx
from utils.pdf_parser import PDFParseError, ParsedDocument, extract_text_from_pdf
from utils.skill_extractor import extract_skills


class UnsupportedFileError(Exception):
    """Raised when an uploaded file has an unsupported extension."""


_SECTION_HEADERS: Dict[str, List[str]] = {
    "summary": ["summary", "objective", "profile", "about me", "career objective"],
    "education": ["education", "academic background", "academics", "qualifications"],
    "experience": [
        "experience",
        "work experience",
        "internship",
        "internships",
        "employment",
        "professional experience",
    ],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "certifications": ["certifications", "certificates", "licenses", "awards & certifications"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tools"],
}


def _match_section_header(line: str) -> str | None:
    """Return canonical section name if a line looks like a section heading."""
    cleaned = re.sub(r"[:\-_|#*]+", " ", line).strip().lower()
    if not cleaned or len(cleaned.split()) > 5:
        return None
    for section, aliases in _SECTION_HEADERS.items():
        if cleaned in aliases:
            return section
    return None


def _segment_sections(text: str) -> Dict[str, List[str]]:
    """Split resume text into logical sections based on detected headings."""
    sections: Dict[str, List[str]] = {
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
        "summary": [],
    }
    current_section: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        header = _match_section_header(line)
        if header is not None:
            current_section = header if header in sections else None
            continue
        if current_section is not None:
            sections[current_section].append(line)

    # Keyword fallback for resumes without explicit section headings
    if not sections["education"]:
        edu_pattern = re.compile(
            r"\b(b\.?tech|b\.?e\.?|b\.?sc|m\.?tech|m\.?sc|mba|bachelor|master|university|college|cgpa|gpa)\b",
            re.IGNORECASE,
        )
        sections["education"] = [
            ln.strip() for ln in text.splitlines() if ln.strip() and edu_pattern.search(ln)
        ][:5]

    if not sections["certifications"]:
        cert_pattern = re.compile(
            r"\b(certified|certification|certificate|coursera|udemy|aws certified|nptel|google)\b",
            re.IGNORECASE,
        )
        sections["certifications"] = [
            ln.strip() for ln in text.splitlines() if ln.strip() and cert_pattern.search(ln)
        ][:5]

    return sections


def _extract_contact_hints(text: str) -> Dict[str, str]:
    """Extract non-sensitive contact/profile metadata if present."""
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+", text, re.IGNORECASE)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+", text, re.IGNORECASE)
    return {
        "email": email_match.group(0) if email_match else "",
        "linkedin": linkedin_match.group(0) if linkedin_match else "",
        "github": github_match.group(0) if github_match else "",
    }


MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB upload cap


def analyze_resume(filename: str, file_bytes: bytes) -> Dict[str, Any]:
    """
    Parse an uploaded PDF or DOCX resume and return structured insights.

    Raises:
        UnsupportedFileError: If file extension, size, or magic bytes are invalid.
        PDFParseError / DOCXParseError: If extraction fails or yields empty text.
    """
    if not file_bytes:
        raise UnsupportedFileError("The uploaded file is empty.")
    if len(file_bytes) > MAX_RESUME_BYTES:
        raise UnsupportedFileError("File size exceeds the 5 MB limit. Please upload a smaller PDF or DOCX.")

    ext = Path(filename).suffix.lower().lstrip(".")
    if ext == "pdf":
        if not file_bytes.lstrip().startswith(b"%PDF-"):
            raise PDFParseError("Invalid PDF signature. Ensure the file is a genuine .pdf document.")
        parsed: ParsedDocument = extract_text_from_pdf(file_bytes)
    elif ext == "docx":
        if not file_bytes.startswith(b"PK\x03\x04"):
            raise DOCXParseError("Invalid DOCX signature. Ensure the file is a genuine .docx Word document.")
        parsed = extract_text_from_docx(file_bytes)
    else:
        raise UnsupportedFileError(
            f"Unsupported file type '.{ext}'. Please upload a PDF (.pdf) or Word (.docx) file."
        )

    skill_result = extract_skills(parsed.text)
    sections = _segment_sections(parsed.text)
    contacts = _extract_contact_hints(parsed.text)

    return {
        "filename": filename,
        "file_type": ext,
        "page_count": parsed.page_count,
        "word_count": parsed.word_count,
        "raw_text": parsed.text,
        "extracted": {
            "skills": skill_result["skills"],
            "skills_by_category": skill_result["by_category"],
            "education": sections["education"][:10],
            "experience": sections["experience"][:15],
            "projects": sections["projects"][:15],
            "certifications": sections["certifications"][:10],
            "summary": sections["summary"][:6],
            "contacts": contacts,
        },
    }
