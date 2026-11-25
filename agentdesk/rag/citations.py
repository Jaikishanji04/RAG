"""Citation formatting and extraction for RAG responses."""
from __future__ import annotations

from typing import Any


def format_citation(chunk: dict[str, Any], file_title_map: dict[str, str] | None = None) -> str:
    """Format inline citation chip for a chunk."""
    file_id = chunk.get("file_id", "")
    metadata = chunk.get("metadata", {}) or {}
    source_type = metadata.get("source_type", "doc")
    location = metadata.get("location") or metadata.get("page") or metadata.get("timestamp") or ""

    filename = (file_title_map or {}).get(file_id, metadata.get("filename", "Document"))

    if location:
        return f"[{filename} · {location}]"
    return f"[{filename}]"


def build_sources_expander_data(chunks: list[dict[str, Any]], file_title_map: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Build structured sources for display in an expander under chat answers."""
    sources = []
    for idx, c in enumerate(chunks):
        file_id = c.get("file_id", "")
        meta = c.get("metadata", {}) or {}
        filename = (file_title_map or {}).get(file_id, meta.get("filename", "Source Document"))
        location = meta.get("location") or (f"Page {meta['page']}" if "page" in meta else "") or (f"[{meta['timestamp']}]" if "timestamp" in meta else "")
        score = c.get("rerank_score") or c.get("similarity") or 0.0

        sources.append({
            "index": idx + 1,
            "filename": filename,
            "location": location,
            "score": round(score, 3) if isinstance(score, (int, float)) else score,
            "content": c.get("content", ""),
        })
    return sources
