"""Repository for connected email accounts with Fernet token encryption."""
from __future__ import annotations

import datetime
import uuid
from typing import Any

from agentdesk.core.config import DEMO_MODE
from agentdesk.core.db import get_admin_client, get_client
from agentdesk.core.logging import get_logger
from agentdesk.core.security import decrypt, encrypt

logger = get_logger(__name__)

# In-memory account store for demo mode & tests
_IN_MEMORY_ACCOUNTS: dict[str, list[dict[str, Any]]] = {}


def _is_valid_uuid(val: str) -> bool:
    try:
        uuid.UUID(str(val))
        return True
    except ValueError:
        return False


class AccountsRepository:
    """Manages connected OAuth accounts (Gmail, Outlook) with encrypted refresh tokens."""

    def __init__(self, user_jwt: str | None = None) -> None:
        self.user_jwt = user_jwt
        self.client = None
        if not DEMO_MODE:
            try:
                self.client = get_client(user_jwt) if user_jwt else get_admin_client()
            except Exception:
                self.client = None

    def save_account(
        self,
        user_id: str,
        provider: str,
        email: str,
        refresh_token: str,
        scopes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Encrypt and save a connected OAuth account."""
        encrypted_token = encrypt(refresh_token)
        account_id = str(uuid.uuid4())
        now_str = datetime.datetime.now(datetime.UTC).isoformat()

        record = {
            "id": account_id,
            "user_id": user_id,
            "provider": provider.lower(),
            "email": email,
            "encrypted_refresh_token": encrypted_token,
            "scopes": scopes or [],
            "is_active": True,
            "created_at": now_str,
            "updated_at": now_str,
        }

        if self.client and not DEMO_MODE:
            try:
                self.client.table("accounts").upsert(record).execute()
                logger.info("Persisted encrypted %s account for user %s", provider, user_id)
            except Exception as exc:
                logger.warning("Could not persist account to Supabase: %s", exc)

        if user_id not in _IN_MEMORY_ACCOUNTS:
            _IN_MEMORY_ACCOUNTS[user_id] = []
        # Update or append
        _IN_MEMORY_ACCOUNTS[user_id] = [a for a in _IN_MEMORY_ACCOUNTS[user_id] if a["email"] != email]
        _IN_MEMORY_ACCOUNTS[user_id].append(record)

        return record

    def get_user_accounts(self, user_id: str, provider: str | None = None) -> list[dict[str, Any]]:
        """List active accounts for user_id (without decrypting tokens)."""
        accounts: list[dict[str, Any]] = []

        if self.client and not DEMO_MODE and _is_valid_uuid(user_id):
            try:
                q = self.client.table("accounts").select("id, user_id, provider, email, scopes, is_active, created_at").eq("user_id", user_id).eq("is_active", True)
                if provider:
                    q = q.eq("provider", provider.lower())
                res = q.execute()
                accounts = res.data or []
            except Exception as exc:
                logger.warning("Failed to fetch accounts from Supabase: %s", exc)

        if not accounts:
            raw = _IN_MEMORY_ACCOUNTS.get(user_id, [])
            accounts = [
                {k: v for k, v in a.items() if k != "encrypted_refresh_token"}
                for a in raw
                if a.get("is_active") and (not provider or a.get("provider") == provider.lower())
            ]

        return accounts

    def get_decrypted_refresh_token(self, account_id: str, user_id: str) -> str | None:
        """Fetch and decrypt the refresh token for a specific account."""
        if self.client and not DEMO_MODE:
            try:
                res = (
                    self.client.table("accounts")
                    .select("encrypted_refresh_token")
                    .eq("id", account_id)
                    .eq("user_id", user_id)
                    .execute()
                )
                if res.data and res.data[0].get("encrypted_refresh_token"):
                    return decrypt(res.data[0]["encrypted_refresh_token"])
            except Exception as exc:
                logger.warning("Failed to fetch encrypted token: %s", exc)

        for a in _IN_MEMORY_ACCOUNTS.get(user_id, []):
            if a["id"] == account_id and a["user_id"] == user_id:
                return decrypt(a["encrypted_refresh_token"])

        return None

    def disconnect_account(self, account_id: str, user_id: str) -> bool:
        """Revoke / deactivate account."""
        if self.client and not DEMO_MODE:
            try:
                self.client.table("accounts").update({"is_active": False}).eq("id", account_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to deactivate account: %s", exc)

        for a in _IN_MEMORY_ACCOUNTS.get(user_id, []):
            if a["id"] == account_id and a["user_id"] == user_id:
                a["is_active"] = False
                return True
        return True


    def delete_all_for_user(self, user_id: str) -> None:
        """Permanently delete all account tokens for a user."""
        _IN_MEMORY_ACCOUNTS.pop(user_id, None)
        if self.client:
            try:
                self.client.table("accounts").delete().eq("user_id", user_id).execute()
            except Exception as exc:
                logger.error("Failed to delete accounts from Supabase: %s", exc)
