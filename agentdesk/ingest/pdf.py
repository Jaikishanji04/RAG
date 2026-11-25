"""PDF text extraction per page using PyMuPDF (fitz)."""
from __future__ import annotations

from typing import Any

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def extract_pdf_pages(file_path_or_bytes: str | bytes) -> list[dict[str, Any]]:
    """Extract text from PDF page by page.
    
    Returns list of {"page": int, "text": str}.
    """
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError:
            raise RuntimeError("PyMuPDF / fitz is required for PDF parsing.")

    pages_data: list[dict[str, Any]] = []

    if isinstance(file_path_or_bytes, bytes):
        doc = fitz.open(stream=file_path_or_bytes, filetype="pdf")
    else:
        doc = fitz.open(file_path_or_bytes)

    try:
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text").strip()
            if text:
                pages_data.append({
                    "page": page_num + 1,
                    "text": text,
                })
    finally:
        doc.close()

    return pages_data
