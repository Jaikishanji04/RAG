"""Text chunking with token estimation and metadata preservation."""
from __future__ import annotations

from typing import Any

from agentdesk.core.config import get_chunking_config
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def chunk_text(
    text: str,
    chunk_size: int = 600,
    chunk_overlap: int = 80,
    metadata: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Chunk a block of text into ~chunk_size word chunks with chunk_overlap."""
    meta = metadata or {}
    words = text.split()
    if not words:
        return []

    chunks: list[dict[str, Any]] = []
    start = 0
    idx = 0

    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk_words = words[start:end]
        chunk_str = " ".join(chunk_words)

        chunk_meta = dict(meta)
        chunk_meta["chunk_index"] = idx
        chunks.append({
            "chunk_index": idx,
            "content": chunk_str,
            "metadata": chunk_meta,
        })
        idx += 1
        if end >= len(words):
            break
        start += chunk_size - chunk_overlap

    return chunks


def chunk_extracted_documents(
    items: list[dict[str, Any]],
    source_type: str,
    user_id: str,
    file_id: str,
) -> list[dict[str, Any]]:
    """Chunk page-by-page, slide-by-slide, or timestamped transcript items.
    
    Each item contains 'text' and location info ('page', 'slide', or 'timestamp').
    """
    cfg = get_chunking_config()
    chunk_size = cfg.get("chunk_size", 600)
    chunk_overlap = cfg.get("chunk_overlap", 80)

    all_chunks: list[dict[str, Any]] = []
    global_idx = 0

    for item in items:
        text = item.get("text", "").strip()
        if not text:
            continue

        loc_meta = {
            "user_id": user_id,
            "file_id": file_id,
            "source_type": source_type,
        }
        if "page" in item:
            loc_meta["page"] = item["page"]
            loc_meta["location"] = f"Page {item['page']}"
        elif "slide" in item:
            loc_meta["slide"] = item["slide"]
            loc_meta["location"] = f"Slide {item['slide']}"
        elif "timestamp" in item:
            loc_meta["timestamp"] = item["timestamp"]
            loc_meta["location"] = f"[{item['timestamp']}]"

        sub_chunks = chunk_text(text, chunk_size, chunk_overlap, metadata=loc_meta)
        for sc in sub_chunks:
            sc["chunk_index"] = global_idx
            sc["user_id"] = user_id
            sc["file_id"] = file_id
            all_chunks.append(sc)
            global_idx += 1

    return all_chunks
