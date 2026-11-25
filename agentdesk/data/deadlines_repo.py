"""Repository for deadlines table with deduplication and status transitions."""
from __future__ import annotations

import datetime
import uuid
from typing import Any

from agentdesk.calendar_sync.extractor import DeadlineItem
from agentdesk.core.config import DEMO_MODE
from agentdesk.core.db import get_admin_client, get_client
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

# In-memory store for demo mode & tests
_IN_MEMORY_DEADLINES: dict[str, list[dict[str, Any]]] = {}


class DeadlinesRepository:
    """Manages deadline records with deduplication by (source_mail_id, title, due_datetime)."""

    def __init__(self, user_jwt: str | None = None) -> None:
        self.user_jwt = user_jwt
        self.client = None
        if not DEMO_MODE:
            try:
                self.client = get_client(user_jwt) if user_jwt else get_admin_client()
            except Exception:
                self.client = None

    def save_deadline(self, user_id: str, item: DeadlineItem) -> tuple[dict[str, Any], bool]:
        """Save a new deadline as 'pending'.
        
        Returns (record, is_new).
        If an entry with the same (source_mail_id, title, due_datetime) exists, it is deduped.
        """
        # Deduplication check
        existing = self.get_user_deadlines(user_id)
        for ex in existing:
            if (
                ex.get("source_mail_id") == item.source_mail_id
                and ex.get("title").lower() == item.title.lower()
                and str(ex.get("due_datetime"))[:10] == str(item.due_datetime)[:10]
            ):
                return ex, False

        record_id = str(uuid.uuid4())
        record = {
            "id": record_id,
            "user_id": user_id,
            "title": item.title,
            "type": item.type,
            "due_datetime": item.due_datetime,
            "timezone": item.timezone,
            "priority": item.priority,
            "source_mail_id": item.source_mail_id,
            "source_snippet": item.source_snippet,
            "confidence": item.confidence,
            "status": "pending", # pending, confirmed, dismissed
            "calendar_event_id": None,
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }

        if self.client and not DEMO_MODE:
            try:
                self.client.table("deadlines").insert(record).execute()
            except Exception as exc:
                logger.warning("Could not persist deadline to Supabase: %s", exc)

        if user_id not in _IN_MEMORY_DEADLINES:
            _IN_MEMORY_DEADLINES[user_id] = []
        _IN_MEMORY_DEADLINES[user_id].insert(0, record)

        return record, True

    def get_user_deadlines(self, user_id: str, status: str | None = None) -> list[dict[str, Any]]:
        """Fetch deadlines for user, optionally filtered by status ('pending', 'confirmed', 'dismissed')."""
        records: list[dict[str, Any]] = []

        if self.client and not DEMO_MODE:
            try:
                q = self.client.table("deadlines").select("*").eq("user_id", user_id)
                if status:
                    q = q.eq("status", status)
                res = q.order("due_datetime").execute()
                records = res.data or []
            except Exception as exc:
                logger.warning("Failed to fetch deadlines from Supabase: %s", exc)

        if not records:
            all_mem = _IN_MEMORY_DEADLINES.get(user_id, [])
            records = [r for r in all_mem if not status or r.get("status") == status]

        records.sort(key=lambda x: str(x.get("due_datetime", "")))
        return records

    def confirm_deadline(self, deadline_id: str, user_id: str, calendar_event_id: str | None = None) -> bool:
        """Mark deadline as confirmed and link calendar event."""
        updates = {"status": "confirmed"}
        if calendar_event_id:
            updates["calendar_event_id"] = calendar_event_id

        if self.client and not DEMO_MODE:
            try:
                self.client.table("deadlines").update(updates).eq("id", deadline_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to confirm deadline in Supabase: %s", exc)

        for d in _IN_MEMORY_DEADLINES.get(user_id, []):
            if d["id"] == deadline_id:
                d.update(updates)
                return True
        return True

    def dismiss_deadline(self, deadline_id: str, user_id: str) -> bool:
        """Mark deadline as dismissed."""
        if self.client and not DEMO_MODE:
            try:
                self.client.table("deadlines").update({"status": "dismissed"}).eq("id", deadline_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to dismiss deadline in Supabase: %s", exc)

        for d in _IN_MEMORY_DEADLINES.get(user_id, []):
            if d["id"] == deadline_id:
                d["status"] = "dismissed"
                return True
        return True

    def undo_confirmation(self, deadline_id: str, user_id: str) -> bool:
        """Revert deadline back to pending."""
        updates = {"status": "pending", "calendar_event_id": None}
        if self.client and not DEMO_MODE:
            try:
                self.client.table("deadlines").update(updates).eq("id", deadline_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to undo deadline in Supabase: %s", exc)

        for d in _IN_MEMORY_DEADLINES.get(user_id, []):
            if d["id"] == deadline_id:
                d.update(updates)
                return True
        return True


    def delete_all_for_user(self, user_id: str) -> None:
        """Permanently delete all deadlines for a user."""
        _IN_MEMORY_DEADLINES.pop(user_id, None)
        if self.client:
            try:
                self.client.table("deadlines").delete().eq("user_id", user_id).execute()
            except Exception as exc:
                logger.error("Failed to delete deadlines from Supabase: %s", exc)
