"""
agentdesk.core.quotas  (extended for Phase 8)
=============================================
Tracks per-user resource usage: storage bytes, monthly LLM calls,
monthly document pages ingested.  All limits come from config/models.yaml.
Writes to an in-process store (always) and optionally syncs to Supabase.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Shared in-process store (thread-safe)
# ---------------------------------------------------------------------------

_lock = threading.Lock()
_store: dict[str, dict[str, Any]] = {}   # user_id → {metric: value}


def _user(user_id: str) -> dict[str, Any]:
    with _lock:
        if user_id not in _store:
            _store[user_id] = {
                "storage_bytes": 0,
                "llm_calls_month": 0,
                "pages_ingested_month": 0,
                "last_reset_month": _current_month(),
            }
        return _store[user_id]


def _current_month() -> str:
    import datetime
    return datetime.date.today().strftime("%Y-%m")


def _maybe_reset(user_id: str) -> None:
    data = _user(user_id)
    current = _current_month()
    if data.get("last_reset_month") != current:
        with _lock:
            _store[user_id]["llm_calls_month"] = 0
            _store[user_id]["pages_ingested_month"] = 0
            _store[user_id]["last_reset_month"] = current


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


class QuotaExceededError(Exception):
    pass


@dataclass
class UsageSummary:
    user_id: str
    storage_bytes: int = 0
    storage_limit_bytes: int = 500 * 1024 * 1024   # 500 MB
    llm_calls_month: int = 0
    llm_calls_limit: int = 500
    pages_ingested_month: int = 0
    pages_limit: int = 1000

    @property
    def storage_pct(self) -> float:
        return min(100.0, self.storage_bytes / max(1, self.storage_limit_bytes) * 100)

    @property
    def llm_pct(self) -> float:
        return min(100.0, self.llm_calls_month / max(1, self.llm_calls_limit) * 100)

    @property
    def pages_pct(self) -> float:
        return min(100.0, self.pages_ingested_month / max(1, self.pages_limit) * 100)

    def to_dict(self) -> dict:
        return {
            "storage_bytes": self.storage_bytes,
            "storage_limit_bytes": self.storage_limit_bytes,
            "storage_pct": round(self.storage_pct, 1),
            "llm_calls_month": self.llm_calls_month,
            "llm_calls_limit": self.llm_calls_limit,
            "llm_pct": round(self.llm_pct, 1),
            "pages_ingested_month": self.pages_ingested_month,
            "pages_limit": self.pages_limit,
            "pages_pct": round(self.pages_pct, 1),
        }


class QuotaManager:
    def __init__(
        self,
        user_id: str | dict[str, Any] = "demo",
        config: dict[str, Any] | None = None,
        **kwargs: Any,
    ):
        if isinstance(user_id, dict):
            self.limits = user_id
            self.user_id = kwargs.get("user_id", "demo")
        else:
            self.user_id = str(user_id)
            self.limits = config or kwargs.get("config") or kwargs.get("limits") or {}

    def validate_upload(
        self,
        file_size_bytes: int,
        current_user_storage_bytes: int = 0,
        current_user_file_count: int = 0,
    ) -> None:
        max_file_size_mb = self.limits.get("max_file_size_mb", 1024)
        if file_size_bytes > max_file_size_mb * 1024 * 1024:
            raise QuotaExceededError(
                f"File size exceeds maximum allowed limit of {max_file_size_mb} MB (1 GB)"
            )

        max_storage_mb = self.limits.get("max_storage_mb", 4096)
        if (current_user_storage_bytes + file_size_bytes) > max_storage_mb * 1024 * 1024:
            raise QuotaExceededError(
                f"Upload would exceed your total storage quota of {max_storage_mb} MB"
            )

        max_files = self.limits.get("max_files", 500)
        if current_user_file_count >= max_files:
            raise QuotaExceededError(
                f"Upload would exceed the maximum allowed limit of {max_files} files"
            )

    def get_usage(self) -> UsageSummary:
        _maybe_reset(self.user_id)
        data = _user(self.user_id)
        return UsageSummary(
            user_id=self.user_id,
            storage_bytes=data["storage_bytes"],
            llm_calls_month=data["llm_calls_month"],
            pages_ingested_month=data["pages_ingested_month"],
        )

    def record_llm_call(self, n: int = 1) -> None:
        _maybe_reset(self.user_id)
        usage = self.get_usage()
        if usage.llm_calls_month + n > usage.llm_calls_limit:
            raise QuotaExceededError(
                f"Monthly LLM call limit ({usage.llm_calls_limit}) exceeded."
            )
        with _lock:
            _store[self.user_id]["llm_calls_month"] += n

    def record_pages(self, n: int) -> None:
        _maybe_reset(self.user_id)
        usage = self.get_usage()
        if usage.pages_ingested_month + n > usage.pages_limit:
            raise QuotaExceededError(
                f"Monthly page-ingestion limit ({usage.pages_limit}) exceeded."
            )
        with _lock:
            _store[self.user_id]["pages_ingested_month"] += n

    def record_storage(self, bytes_delta: int) -> None:
        usage = self.get_usage()
        new_total = usage.storage_bytes + bytes_delta
        if new_total > usage.storage_limit_bytes:
            raise QuotaExceededError(
                f"Storage limit ({usage.storage_limit_bytes // (1024**2)} MB) exceeded."
            )
        with _lock:
            _store[self.user_id]["storage_bytes"] = max(0, new_total)

    def reset_all(self) -> None:
        """Wipe all usage for this user (used by 'delete my data')."""
        with _lock:
            _store.pop(self.user_id, None)
