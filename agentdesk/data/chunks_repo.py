"""Repository for chunks table and vector embeddings."""
from __future__ import annotations

import uuid
from typing import Any

from agentdesk.core.db import get_admin_client, get_client
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


class ChunkRepository:
    """Manages chunk and vector embedding persistence with user_id scoping."""

    def __init__(self, user_jwt: str | None = None) -> None:
        self.user_jwt = user_jwt
        try:
            self.client = get_client(user_jwt) if user_jwt else get_admin_client()
        except Exception:
            self.client = None

    def insert_chunks(self, chunks: list[dict[str, Any]]) -> None:
        """Batch insert chunks with vector embeddings."""
        if not chunks:
            return

        records = []
        for c in chunks:
            records.append({
                "id": c.get("id") or str(uuid.uuid4()),
                "user_id": c["user_id"],
                "file_id": c["file_id"],
                "chunk_index": c["chunk_index"],
                "content": c["content"],
                "embedding": c.get("embedding"),
                "metadata": c.get("metadata", {}),
            })

        if self.client:
            try:
                # Batch in groups of 50
                batch_size = 50
                for i in range(0, len(records), batch_size):
                    batch = records[i : i + batch_size]
                    self.client.table("chunks").insert(batch).execute()
                logger.info("Persisted %d chunks with embeddings to Supabase.", len(records))
            except Exception as exc:
                logger.warning("Could not persist chunks to Supabase: %s", exc)

    def get_chunks_by_file(self, file_id: str, user_id: str) -> list[dict[str, Any]]:
        """Get all chunks for a file, strictly verified by user_id."""
        if self.client:
            try:
                res = (
                    self.client.table("chunks")
                    .select("*")
                    .eq("file_id", file_id)
                    .eq("user_id", user_id)
                    .order("chunk_index")
                    .execute()
                )
                return res.data or []
            except Exception as exc:
                logger.warning("Could not fetch chunks for file %s: %s", file_id, exc)
        return []
