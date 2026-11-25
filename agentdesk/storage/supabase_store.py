"""Supabase Storage implementation of FileStore.

Files are stored in private buckets under per-user directories:
    user-files/{user_id}/{filename}
"""
from __future__ import annotations

from typing import BinaryIO

from agentdesk.core.config import (
    SUPABASE_BUCKET,
    SUPABASE_SERVICE_ROLE_KEY,
    SUPABASE_URL,
)
from agentdesk.core.logging import get_logger
from agentdesk.storage.filestore import FileStore

logger = get_logger(__name__)


class SupabaseFileStore(FileStore):
    """FileStore backed by Supabase Storage."""

    def __init__(self, bucket_name: str | None = None) -> None:
        self.bucket_name = bucket_name or SUPABASE_BUCKET or "user-files"
        from supabase import create_client
        self._client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
        self._storage = self._client.storage.from_(self.bucket_name)

    def upload(
        self,
        file_data: bytes | BinaryIO,
        destination_path: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload to Supabase Storage."""
        raw_bytes = file_data.read() if hasattr(file_data, "read") else file_data
        try:
            self._storage.upload(
                path=destination_path,
                file=raw_bytes,
                file_options={"content-type": content_type, "upsert": "true"},
            )
            logger.info("Uploaded file to Supabase storage: %s", destination_path)
            return destination_path
        except Exception as exc:
            logger.error("Supabase upload failed for %s: %s", destination_path, exc)
            raise

    def download(self, storage_path: str) -> bytes:
        """Download bytes from Supabase Storage."""
        try:
            return self._storage.download(storage_path)
        except Exception as exc:
            logger.error("Supabase download failed for %s: %s", storage_path, exc)
            raise

    def delete(self, storage_path: str) -> bool:
        """Delete from Supabase Storage."""
        try:
            res = self._storage.remove([storage_path])
            logger.info("Deleted from Supabase storage: %s", storage_path)
            return True
        except Exception as exc:
            logger.warning("Supabase delete failed for %s: %s", storage_path, exc)
            return False

    def get_signed_url(self, storage_path: str, expires_in_seconds: int = 3600) -> str:
        """Create a temporary signed URL."""
        try:
            res = self._storage.create_signed_url(storage_path, expires_in_seconds)
            if isinstance(res, dict) and "signedURL" in res:
                return res["signedURL"]
            elif hasattr(res, "get"):
                return res.get("signedURL", "") or res.get("signedUrl", "")
            return str(res)
        except Exception as exc:
            logger.error("Failed to generate signed URL for %s: %s", storage_path, exc)
            raise

    def exists(self, storage_path: str) -> bool:
        """Check if file exists in bucket."""
        try:
            folder = "/".join(storage_path.split("/")[:-1])
            filename = storage_path.split("/")[-1]
            files = self._storage.list(folder)
            return any(f.get("name") == filename for f in files)
        except Exception:
            return False
