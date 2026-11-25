"""Repository for library_items, summaries, folders, and tags."""
from __future__ import annotations

import datetime
import uuid
from typing import Any

from agentdesk.core.config import DEMO_MODE
from agentdesk.core.db import get_admin_client, get_client
from agentdesk.core.logging import get_logger
from agentdesk.library.tagging import suggest_tags

logger = get_logger(__name__)

# In-memory store for Demo Mode and offline testing
_IN_MEMORY_LIBRARY: dict[str, list[dict[str, Any]]] = {}
_IN_MEMORY_FOLDERS: dict[str, list[dict[str, Any]]] = {}


class LibraryRepository:
    """Manages library items, multi-kind summaries, tags, and collections."""

    def __init__(self, user_jwt: str | None = None) -> None:
        self.user_jwt = user_jwt
        self.client = None
        if not DEMO_MODE:
            try:
                self.client = get_client(user_jwt) if user_jwt else get_admin_client()
            except Exception:
                self.client = None

    def create_library_item(
        self,
        user_id: str,
        title: str,
        source_type: str,
        file_id: str | None = None,
        source_url: str | None = None,
        duration: str | None = None,
        page_count: int | None = None,
        language: str = "English",
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a new library item with auto-suggested or provided tags."""
        item_id = str(uuid.uuid4())
        auto_tags = tags or suggest_tags(title, title)

        now_str = datetime.datetime.now(datetime.UTC).isoformat()
        item = {
            "id": item_id,
            "user_id": user_id,
            "title": title,
            "source_type": source_type,
            "source_url": source_url,
            "file_id": file_id,
            "duration": duration,
            "page_count": page_count,
            "language": language,
            "favorite": False,
            "folder_id": None,
            "status": "ready",
            "tags": auto_tags,
            "summaries": [],
            "created_at": now_str,
            "updated_at": now_str,
        }

        # Save to Supabase if live and configured
        if self.client and not DEMO_MODE:
            try:
                db_item = {k: v for k, v in item.items() if k not in ["tags", "summaries"]}
                self.client.table("library_items").insert(db_item).execute()
                for t in auto_tags:
                    self.add_tag(item_id, user_id, t)
            except Exception as exc:
                logger.warning("Could not persist library item to Supabase: %s", exc)

        # Always maintain in-memory cache for fast UI & demo mode
        if user_id not in _IN_MEMORY_LIBRARY:
            _IN_MEMORY_LIBRARY[user_id] = []
        _IN_MEMORY_LIBRARY[user_id].insert(0, item)

        return item

    def add_summary(
        self,
        item_id: str,
        user_id: str,
        kind: str,
        content: str,
        model_used: str = "Qwen/Qwen2.5-72B-Instruct",
        length_setting: str = "medium",
    ) -> dict[str, Any]:
        """Save a generated summary for an item."""
        summary_record = {
            "id": str(uuid.uuid4()),
            "item_id": item_id,
            "user_id": user_id,
            "kind": kind,
            "content": content,
            "model_used": model_used,
            "length_setting": length_setting,
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }

        if self.client and not DEMO_MODE:
            try:
                self.client.table("summaries").insert(summary_record).execute()
            except Exception as exc:
                logger.warning("Could not persist summary to Supabase: %s", exc)

        # Update in-memory item
        user_items = _IN_MEMORY_LIBRARY.get(user_id, [])
        for it in user_items:
            if it["id"] == item_id:
                it["summaries"] = [s for s in it.get("summaries", []) if s.get("kind") != kind]
                it["summaries"].append(summary_record)
                break

        return summary_record

    def get_user_items(
        self,
        user_id: str,
        source_type: str | None = None,
        search_query: str | None = None,
        favorite_only: bool = False,
        tag: str | None = None,
        folder_id: str | None = None,
        sort_by: str = "newest",
    ) -> list[dict[str, Any]]:
        """Retrieve user items with filtering, search, and sorting."""
        items: list[dict[str, Any]] = []

        if self.client and not DEMO_MODE:
            try:
                query = self.client.table("library_items").select("*, summaries(*)").eq("user_id", user_id)
                if favorite_only:
                    query = query.eq("favorite", True)
                if folder_id:
                    query = query.eq("folder_id", folder_id)
                res = query.order("created_at", desc=True).execute()
                items = res.data or []
            except Exception as exc:
                logger.warning("Failed to fetch library items from Supabase: %s", exc)

        if not items:
            items = list(_IN_MEMORY_LIBRARY.get(user_id, []))

        # Apply filtering
        filtered = []
        for it in items:
            st = it.get("source_type", "").lower()
            if source_type:
                st_filter = source_type.lower()
                if st_filter == "video_audio":
                    if st not in ["video", "audio", "youtube"]:
                        continue
                elif st_filter == "pdf_docs":
                    if st not in ["pdf", "pptx", "doc"]:
                        continue
                elif st_filter == "sheets":
                    if st not in ["sheet", "csv", "xlsx"]:
                        continue
                elif st != st_filter:
                    continue

            if favorite_only and not it.get("favorite"):
                continue

            if folder_id and it.get("folder_id") != folder_id:
                continue

            if tag and tag.lower() not in [t.lower() for t in it.get("tags", [])]:
                continue

            if search_query:
                q = search_query.lower()
                title_match = q in it.get("title", "").lower()
                tag_match = any(q in t.lower() for t in it.get("tags", []))
                summary_match = any(q in s.get("content", "").lower() for s in it.get("summaries", []))
                if not (title_match or tag_match or summary_match):
                    continue

            filtered.append(it)

        if sort_by == "oldest":
            filtered.sort(key=lambda x: x.get("created_at", ""))
        elif sort_by == "title":
            filtered.sort(key=lambda x: x.get("title", "").lower())
        elif sort_by == "duration_pages":
            filtered.sort(key=lambda x: str(x.get("duration") or x.get("page_count") or 0), reverse=True)
        else: # newest
            filtered.sort(key=lambda x: x.get("created_at", ""), reverse=True)

        return filtered

    def get_item_details(self, item_id: str, user_id: str) -> dict[str, Any] | None:
        """Fetch item with full summaries and tags, strictly scoped by user_id."""
        items = self.get_user_items(user_id)
        for it in items:
            if it.get("id") == item_id and it.get("user_id") == user_id:
                return it
        return None

    def update_item(
        self,
        item_id: str,
        user_id: str,
        title: str | None = None,
        favorite: bool | None = None,
        folder_id: str | None = None,
    ) -> bool:
        """Update library item attributes."""
        updates: dict[str, Any] = {"updated_at": datetime.datetime.now(datetime.UTC).isoformat()}
        if title is not None:
            updates["title"] = title
        if favorite is not None:
            updates["favorite"] = favorite
        if folder_id is not None:
            updates["folder_id"] = folder_id

        if self.client and not DEMO_MODE:
            try:
                self.client.table("library_items").update(updates).eq("id", item_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to update item in Supabase: %s", exc)

        for it in _IN_MEMORY_LIBRARY.get(user_id, []):
            if it["id"] == item_id:
                it.update(updates)
                return True
        return True

    def delete_item(self, item_id: str, user_id: str) -> bool:
        """Cascade delete library item, summaries, tags, chunks, and storage file."""
        if self.client and not DEMO_MODE:
            try:
                res = self.client.table("library_items").select("file_id").eq("id", item_id).eq("user_id", user_id).execute()
                if res.data:
                    file_id = res.data[0].get("file_id")
                    if file_id:
                        self.client.table("chunks").delete().eq("file_id", file_id).eq("user_id", user_id).execute()
                        self.client.table("files").delete().eq("id", file_id).eq("user_id", user_id).execute()

                self.client.table("summaries").delete().eq("item_id", item_id).eq("user_id", user_id).execute()
                self.client.table("library_items").delete().eq("id", item_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to cascade delete item in Supabase: %s", exc)

        if user_id in _IN_MEMORY_LIBRARY:
            _IN_MEMORY_LIBRARY[user_id] = [it for it in _IN_MEMORY_LIBRARY[user_id] if it["id"] != item_id]

        return True

    def add_tag(self, item_id: str, user_id: str, tag_name: str) -> None:
        """Add tag to library item."""
        tag_clean = tag_name.strip().lower()
        if not tag_clean:
            return
        for it in _IN_MEMORY_LIBRARY.get(user_id, []):
            if it["id"] == item_id:
                if tag_clean not in it.get("tags", []):
                    it.setdefault("tags", []).append(tag_clean)
                break

    def remove_tag(self, item_id: str, user_id: str, tag_name: str) -> None:
        """Remove tag from library item."""
        for it in _IN_MEMORY_LIBRARY.get(user_id, []):
            if it["id"] == item_id:
                it["tags"] = [t for t in it.get("tags", []) if t.lower() != tag_name.lower()]
                break

    def get_user_folders(self, user_id: str) -> list[dict[str, Any]]:
        """List user organization folders."""
        return _IN_MEMORY_FOLDERS.get(user_id, [])

    def create_folder(self, user_id: str, name: str) -> dict[str, Any]:
        """Create a new folder for library items."""
        folder = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "name": name.strip(),
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }
        if user_id not in _IN_MEMORY_FOLDERS:
            _IN_MEMORY_FOLDERS[user_id] = []
        _IN_MEMORY_FOLDERS[user_id].append(folder)
        return folder


    def delete_all_for_user(self, user_id: str) -> None:
        """Permanently delete all library items for a user (GDPR/data deletion)."""
        _IN_MEMORY_LIBRARY.pop(user_id, None)
        _IN_MEMORY_FOLDERS.pop(user_id, None)
        if self.client:
            try:
                self.client.table("library_items").delete().eq("user_id", user_id).execute()
            except Exception as exc:
                logger.error("Failed to delete library items from Supabase: %s", exc)
