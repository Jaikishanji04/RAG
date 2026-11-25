"""Repository for files table."""
from __future__ import annotations

import uuid
from typing import Any

from agentdesk.core.db import get_admin_client, get_client
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


class FileRepository:
    """Manages file metadata persistence with strict user_id scoping."""

    def __init__(self, user_jwt: str | None = None) -> None:
        self.user_jwt = user_jwt
        try:
            self.client = get_client(user_jwt) if user_jwt else get_admin_client()
        except Exception:
            self.client = None

    def create_file_record(
        self,
        user_id: str,
        filename: str,
        file_type: str,
        file_size: int,
        storage_path: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Insert a new file record."""
        record = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "filename": filename,
            "file_type": file_type,
            "file_size": file_size,
            "storage_path": storage_path,
            "status": "processing",
            "metadata": metadata or {},
        }
        if self.client:
            try:
                res = self.client.table("files").insert(record).execute()
                if res.data:
                    return res.data[0]
            except Exception as exc:
                logger.warning("Could not persist file record to Supabase: %s", exc)

        return record

    def update_status(self, file_id: str, user_id: str, status: str) -> None:
        """Update file processing status."""
        if self.client:
            try:
                self.client.table("files").update({"status": status}).eq("id", file_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to update file status: %s", exc)

    def get_user_files(self, user_id: str) -> list[dict[str, Any]]:
        """List files owned by user_id."""
        if self.client:
            try:
                res = self.client.table("files").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
                return res.data or []
            except Exception as exc:
                logger.warning("Failed to fetch user files: %s", exc)
        return []

    def get_user_storage_usage(self, user_id: str) -> tuple[int, int]:
        """Returns (total_bytes, file_count) for quota checking."""
        files = self.get_user_files(user_id)
        total_bytes = sum(f.get("file_size", 0) for f in files)
        return total_bytes, len(files)
