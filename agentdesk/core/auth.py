"""Authentication helpers for AgentDesk with Supabase sync and Google OAuth."""
from __future__ import annotations

import uuid
from typing import Any

from agentdesk.core.config import DEMO_MODE, SUPABASE_SERVICE_ROLE_KEY
from agentdesk.core.db import get_admin_client
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def get_or_create_supabase_user(email: str, name: str | None = None) -> dict[str, Any]:
    """Find a user by email in Supabase Auth, or automatically create one."""
    clean_email = email.strip().lower()
    fallback_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, clean_email))

    if DEMO_MODE or not SUPABASE_SERVICE_ROLE_KEY:
        return {
            "id": fallback_id,
            "email": clean_email,
            "name": name or clean_email.split("@")[0],
        }

    try:
        sb = get_admin_client()
        # Search existing users
        users = sb.auth.admin.list_users()
        for u in users:
            if u.email and u.email.strip().lower() == clean_email:
                return {
                    "id": str(u.id),
                    "email": u.email,
                    "name": name or u.user_metadata.get("full_name") or clean_email.split("@")[0],
                }

        # User doesn't exist yet: auto-create confirmed user
        new_user = sb.auth.admin.create_user({
            "email": clean_email,
            "email_confirm": True,
            "user_metadata": {"full_name": name or clean_email.split("@")[0]},
        })
        user_obj = new_user.user
        logger.info("Auto-created Supabase user for %s (id: %s)", clean_email, user_obj.id)
        return {
            "id": str(user_obj.id),
            "email": user_obj.email,
            "name": name or clean_email.split("@")[0],
        }
    except Exception as exc:
        logger.warning("Could not sync user with Supabase Auth: %s. Using deterministic UUID.", exc)
        return {
            "id": fallback_id,
            "email": clean_email,
            "name": name or clean_email.split("@")[0],
        }
