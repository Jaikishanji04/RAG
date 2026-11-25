"""Document exporters for AgentDesk Library: Markdown, DOCX, PDF, and ZIP bundles."""
from __future__ import annotations

import io
import zipfile
from typing import Any

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def export_markdown(title: str, summaries: dict[str, str], metadata: dict[str, Any] | None = None) -> bytes:
    """Generate structured Markdown document."""
    meta = metadata or {}
    lines = [
        f"# {title}",
        "",
        f"**Source Type:** {meta.get('source_type', 'Document').title()}  ",
        f"**Date:** {meta.get('created_at', 'N/A')}  ",
        f"**Language:** {meta.get('language', 'English')}  ",
    ]
    if meta.get("duration"):
        lines.append(f"**Duration:** {meta['duration']}  ")
    if meta.get("page_count"):
        lines.append(f"**Pages / Rows:** {meta['page_count']}  ")
    lines.append("\n---\n")

    for kind, content in summaries.items():
        heading = kind.replace("_", " ").title()
        lines.append(f"## {heading}\n")
        lines.append(content)
        lines.append("\n\n---\n")

    doc_str = "\n".join(lines)
    return doc_str.encode("utf-8")


def export_docx(title: str, summaries: dict[str, str], metadata: dict[str, Any] | None = None) -> bytes:
    """Generate Microsoft Word (.docx) document using python-docx."""
    try:
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
    except ImportError:
        logger.warning("python-docx not installed. Returning markdown fallback as bytes.")
        return export_markdown(title, summaries, metadata)

    doc = Document()
    meta = metadata or {}

    # Title
    p_title = doc.add_heading(title, level=0)
    p_title.runs[0].font.color.rgb = RGBColor(13, 115, 119) # Dark teal

    # Metadata subtitle
    p_meta = doc.add_paragraph()
    p_meta.add_run(f"Source Type: {meta.get('source_type', 'Document').title()} | ").bold = True
    p_meta.add_run(f"Language: {meta.get('language', 'English')} | ")
    if meta.get("duration"):
        p_meta.add_run(f"Duration: {meta['duration']} | ")
    if meta.get("page_count"):
        p_meta.add_run(f"Pages: {meta['page_count']} | ")
    p_meta.add_run(f"Date: {meta.get('created_at', 'N/A')}")

    doc.add_paragraph("—" * 35)

    # Summaries sections
    for kind, content in summaries.items():
        heading_title = kind.replace("_", " ").title()
        doc.add_heading(heading_title, level=1)
        for para in content.split("\n\n"):
            clean_para = para.strip()
            if clean_para:
                doc.add_paragraph(clean_para)

    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


def export_pdf(title: str, summaries: dict[str, str], metadata: dict[str, Any] | None = None) -> bytes:
    """Generate PDF document using ReportLab."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer
    except ImportError:
        logger.warning("reportlab not installed. Returning markdown bytes.")
        return export_markdown(title, summaries, metadata)

    bio = io.BytesIO()
    doc = SimpleDocTemplate(
        bio,
        pagesize=letter,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45,
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0D7377"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "CustomH2",
        parent=styles["Heading2"],
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#C0633E"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#222222"),
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "CustomMeta",
        parent=styles["Italic"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#666666"),
        spaceAfter=10,
    )

    story = []
    meta = metadata or {}

    # Title & Metadata
    story.append(Paragraph(title, title_style))
    meta_info = f"<b>Type:</b> {meta.get('source_type', 'Document').title()} &nbsp;|&nbsp; <b>Language:</b> {meta.get('language', 'English')}"
    if meta.get("duration"):
        meta_info += f" &nbsp;|&nbsp; <b>Duration:</b> {meta['duration']}"
    if meta.get("page_count"):
        meta_info += f" &nbsp;|&nbsp; <b>Pages:</b> {meta['page_count']}"
    story.append(Paragraph(meta_info, meta_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E0E0E0"), spaceAfter=12))

    # Summaries
    for kind, content in summaries.items():
        heading = kind.replace("_", " ").title()
        story.append(Paragraph(heading, h2_style))
        for p in content.split("\n\n"):
            clean = p.strip().replace("\n", "<br/>")
            # Escape XML entities for ReportLab Paragraph
            clean = clean.replace("&", "&amp;").replace("<br/>", "___BR___").replace("<", "&lt;").replace(">", "&gt;").replace("___BR___", "<br/>")
            if clean:
                story.append(Paragraph(clean, body_style))
        story.append(Spacer(1, 10))

    doc.build(story)
    return bio.getvalue()


def create_export_bundle_zip(items: list[dict[str, Any]]) -> bytes:
    """Create a ZIP archive containing Markdown, PDF, and DOCX exports of all given items."""
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, item in enumerate(items):
            title = item.get("title", f"document_{idx+1}")
            safe_title = "".join(c if c.isalnum() or c in "._- " else "_" for c in title).strip()[:50]
            summaries = {s.get("kind", "summary"): s.get("content", "") for s in item.get("summaries", [])}

            md_bytes = export_markdown(title, summaries, item)
            zf.writestr(f"{safe_title}/{safe_title}.md", md_bytes)

            try:
                docx_bytes = export_docx(title, summaries, item)
                zf.writestr(f"{safe_title}/{safe_title}.docx", docx_bytes)
            except Exception as e:
                logger.warning("Failed to bundle docx for %s: %s", title, e)

            try:
                pdf_bytes = export_pdf(title, summaries, item)
                zf.writestr(f"{safe_title}/{safe_title}.pdf", pdf_bytes)
            except Exception as e:
                logger.warning("Failed to bundle pdf for %s: %s", title, e)

    return bio.getvalue()
