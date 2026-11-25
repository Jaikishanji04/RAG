"""Database client factory for AgentDesk.

- User-facing code: call `get_client(jwt)` → uses anon key + user JWT (RLS applies).
- Server-side / admin code: call `get_admin_client()` → uses service-role key.
- Direct Postgres: call `get_engine()` → SQLAlchemy engine for Alembic / workers.

NEVER log or return raw keys. NEVER call get_admin_client() from Streamlit pages.
"""
from __future__ import annotations

from functools import lru_cache

from agentdesk.core.config import (
    SUPABASE_ANON_KEY,
    SUPABASE_DB_URL,
    SUPABASE_SERVICE_ROLE_KEY,
    SUPABASE_URL,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def get_client(user_jwt: str | None = None):
    """Return a Supabase client scoped to the authenticated user (RLS applies)."""
    try:
        from supabase import Client, create_client
        client: Client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
        if user_jwt and user_jwt.count(".") == 2:
            try:
                client.auth.set_session(user_jwt, "")
            except Exception as e:
                logger.debug("set_session with user_jwt failed: %s", e)
        return client
    except Exception as exc:
        logger.error("Failed to create Supabase client: %s", type(exc).__name__)
        raise


def get_admin_client():
    """Return a privileged Supabase client. Use ONLY in server-side code."""
    if not SUPABASE_SERVICE_ROLE_KEY:
        raise OSError("SUPABASE_SERVICE_ROLE_KEY is not set")
    from supabase import create_client
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


@lru_cache(maxsize=1)
def get_engine():
    """Return a SQLAlchemy engine for direct Postgres access (Alembic, workers)."""
    if not SUPABASE_DB_URL:
        raise OSError("SUPABASE_DB_URL is not set")
    from sqlalchemy import create_engine
    return create_engine(SUPABASE_DB_URL, pool_pre_ping=True, pool_size=5, max_overflow=10)
