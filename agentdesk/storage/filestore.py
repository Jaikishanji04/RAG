"""Abstract FileStore interface for AgentDesk storage.

Allows switching seamlessly between Supabase Storage and S3/R2 via FILESTORE_BACKEND.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import BinaryIO


class FileStore(ABC):
    """Abstract interface for storing and retrieving user-uploaded files."""

    @abstractmethod
    def upload(
        self,
        file_data: bytes | BinaryIO,
        destination_path: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload file bytes/stream to destination_path. Returns the storage path."""

    @abstractmethod
    def download(self, storage_path: str) -> bytes:
        """Download file bytes from storage_path."""

    @abstractmethod
    def delete(self, storage_path: str) -> bool:
        """Delete file at storage_path. Returns True if deleted or did not exist."""

    @abstractmethod
    def get_signed_url(self, storage_path: str, expires_in_seconds: int = 3600) -> str:
        """Generate a short-lived signed URL for accessing the private file."""

    @abstractmethod
    def exists(self, storage_path: str) -> bool:
        """Check whether a file exists at storage_path."""


def get_filestore() -> FileStore:
    """Factory to instantiate the configured FileStore implementation."""
    from agentdesk.core.config import FILESTORE_BACKEND
    if FILESTORE_BACKEND.lower() == "s3":
        from agentdesk.storage.s3_store import S3FileStore
        return S3FileStore()
    else:
        from agentdesk.storage.supabase_store import SupabaseFileStore
        return SupabaseFileStore()
