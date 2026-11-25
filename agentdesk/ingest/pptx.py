"""PowerPoint text extraction per slide using python-pptx."""
from __future__ import annotations

import io
from typing import Any

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def extract_pptx_slides(file_path_or_bytes: str | bytes) -> list[dict[str, Any]]:
    """Extract text from PowerPoint presentations slide by slide.
    
    Returns list of {"slide": int, "text": str}.
    """
    try:
        from pptx import Presentation
    except ImportError:
        raise RuntimeError("python-pptx is required for PPTX parsing.")

    if isinstance(file_path_or_bytes, bytes):
        prs = Presentation(io.BytesIO(file_path_or_bytes))
    else:
        prs = Presentation(file_path_or_bytes)

    slides_data: list[dict[str, Any]] = []

    for idx, slide in enumerate(prs.slides):
        slide_texts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    line = paragraph.text.strip()
                    if line:
                        slide_texts.append(line)
        full_slide_text = "\n".join(slide_texts)
        if full_slide_text:
            slides_data.append({
                "slide": idx + 1,
                "text": full_slide_text,
            })

    return slides_data
