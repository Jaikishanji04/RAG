"""S3-compatible FileStore (Cloudflare R2, AWS S3, MinIO)."""
from __future__ import annotations

from typing import BinaryIO

from agentdesk.core.config import S3_ACCESS_KEY, S3_BUCKET, S3_ENDPOINT, S3_SECRET_KEY
from agentdesk.core.logging import get_logger
from agentdesk.storage.filestore import FileStore

logger = get_logger(__name__)


class S3FileStore(FileStore):
    """FileStore backed by any S3-compatible service (e.g. Cloudflare R2)."""

    def __init__(self) -> None:
        self.bucket = S3_BUCKET or "user-files"
        try:
            import boto3
            self._s3 = boto3.client(
                "s3",
                endpoint_url=S3_ENDPOINT or None,
                aws_access_key_id=S3_ACCESS_KEY,
                aws_secret_access_key=S3_SECRET_KEY,
            )
        except ImportError:
            logger.warning("boto3 is not installed. S3FileStore requires boto3.")
            self._s3 = None

    def upload(
        self,
        file_data: bytes | BinaryIO,
        destination_path: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        if not self._s3:
            raise RuntimeError("boto3 is not installed.")
        raw_bytes = file_data.read() if hasattr(file_data, "read") else file_data
        self._s3.put_object(
            Bucket=self.bucket,
            Key=destination_path,
            Body=raw_bytes,
            ContentType=content_type,
        )
        return destination_path

    def download(self, storage_path: str) -> bytes:
        if not self._s3:
            raise RuntimeError("boto3 is not installed.")
        resp = self._s3.get_object(Bucket=self.bucket, Key=storage_path)
        return resp["Body"].read()

    def delete(self, storage_path: str) -> bool:
        if not self._s3:
            return False
        try:
            self._s3.delete_object(Bucket=self.bucket, Key=storage_path)
            return True
        except Exception as exc:
            logger.warning("S3 delete failed for %s: %s", storage_path, exc)
            return False

    def get_signed_url(self, storage_path: str, expires_in_seconds: int = 3600) -> str:
        if not self._s3:
            raise RuntimeError("boto3 is not installed.")
        return self._s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": storage_path},
            ExpiresIn=expires_in_seconds,
        )

    def exists(self, storage_path: str) -> bool:
        if not self._s3:
            return False
        try:
            self._s3.head_object(Bucket=self.bucket, Key=storage_path)
            return True
        except Exception:
            return False
