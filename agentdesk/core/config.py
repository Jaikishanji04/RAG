"""Central configuration loader for AgentDesk.

Reads environment variables and config/models.yaml.
Never prints or logs secret values.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# Load .env from project root (two levels up from this file)
_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env", override=False)


@lru_cache(maxsize=1)
def _load_yaml() -> dict[str, Any]:
    yaml_path = Path(__file__).resolve().parents[1] / "config" / "models.yaml"
    with yaml_path.open() as f:
        return yaml.safe_load(f)


def _get(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


# ── Supabase ──────────────────────────────────────────────────────────────────
SUPABASE_URL: str = _get("SUPABASE_URL")
SUPABASE_ANON_KEY: str = _get("SUPABASE_ANON_KEY")
SUPABASE_SERVICE_ROLE_KEY: str = _get("SUPABASE_SERVICE_ROLE_KEY")
SUPABASE_DB_URL: str = _get("SUPABASE_DB_URL")
SUPABASE_BUCKET: str = _get("SUPABASE_BUCKET", "user-files")

# ── HF Inference ──────────────────────────────────────────────────────────────
HF_API_TOKEN: str = _get("HF_API_TOKEN")

# ── Google OAuth ──────────────────────────────────────────────────────────────
GOOGLE_OAUTH_CLIENT_ID: str = _get("GOOGLE_OAUTH_CLIENT_ID")
GOOGLE_OAUTH_CLIENT_SECRET: str = _get("GOOGLE_OAUTH_CLIENT_SECRET")
GOOGLE_REDIRECT_URI: str = _get("GOOGLE_REDIRECT_URI", "http://localhost:8501/Inbox_Agent")

# ── Azure / Outlook ───────────────────────────────────────────────────────────
AZURE_CLIENT_ID: str = _get("AZURE_CLIENT_ID")
AZURE_CLIENT_SECRET: str = _get("AZURE_CLIENT_SECRET")
AZURE_TENANT_ID: str = _get("AZURE_TENANT_ID", "common")

# ── Security ──────────────────────────────────────────────────────────────────
FERNET_KEY: str = _get("FERNET_KEY")
APP_SECRET_KEY: str = _get("APP_SECRET_KEY")

# ── Free Cloud LLM Providers (Groq / Gemini) ──────────────────────────────────
GROQ_API_KEY: str = _get("GROQ_API_KEY")
GEMINI_API_KEY: str = _get("GEMINI_API_KEY")

# ── Storage backend ───────────────────────────────────────────────────────────
FILESTORE_BACKEND: str = _get("FILESTORE_BACKEND", "supabase")
S3_ENDPOINT: str = _get("S3_ENDPOINT")
S3_ACCESS_KEY: str = _get("S3_ACCESS_KEY")
S3_SECRET_KEY: str = _get("S3_SECRET_KEY")
S3_BUCKET: str = _get("S3_BUCKET")

# ── SMTP ──────────────────────────────────────────────────────────────────────
SMTP_HOST: str = _get("SMTP_HOST")
SMTP_PORT: int = int(_get("SMTP_PORT", "587"))
SMTP_USER: str = _get("SMTP_USER")
SMTP_PASSWORD: str = _get("SMTP_PASSWORD")

# ── App ───────────────────────────────────────────────────────────────────────
DEMO_MODE: bool = _get("DEMO_MODE", "false").lower() == "true"
APP_BASE_URL: str = _get("APP_BASE_URL", "http://localhost:8501")

# ── Models (from yaml, overridable by env) ────────────────────────────────────
def get_model_config() -> dict[str, Any]:
    cfg = _load_yaml()["models"]
    # Allow env-var overrides
    if os.getenv("LLM_MODEL"):
        cfg["llm"]["primary"] = os.getenv("LLM_MODEL")
    if os.getenv("EMBEDDING_MODEL"):
        cfg["embeddings"]["model"] = os.getenv("EMBEDDING_MODEL")
    if os.getenv("STT_MODEL"):
        cfg["stt"]["primary"] = os.getenv("STT_MODEL")
    return cfg


def get_quota_config() -> dict[str, Any]:
    return _load_yaml()["quotas"]


def get_chunking_config() -> dict[str, Any]:
    return _load_yaml()["chunking"]


def get_inference_config() -> dict[str, Any]:
    return _load_yaml()["inference"]


# ── Settings container for object-oriented access ───────────────────────────
class Settings:
    @property
    def demo_mode(self) -> bool:
        return os.getenv("DEMO_MODE", "false").lower() == "true"

    @property
    def hf_api_token(self) -> str:
        return os.getenv("HF_API_TOKEN", "").strip()

    @property
    def supabase_url(self) -> str:
        return os.getenv("SUPABASE_URL", "").strip()

    @property
    def supabase_anon_key(self) -> str:
        return os.getenv("SUPABASE_ANON_KEY", "").strip()

    @property
    def supabase_service_role_key(self) -> str:
        return os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    @property
    def supabase_db_url(self) -> str:
        return os.getenv("SUPABASE_DB_URL", "").strip()

    @property
    def supabase_bucket(self) -> str:
        return os.getenv("SUPABASE_BUCKET", "user-files").strip()

    @property
    def fernet_key(self) -> str:
        return os.getenv("FERNET_KEY", "").strip()

    @property
    def app_secret_key(self) -> str:
        return os.getenv("APP_SECRET_KEY", "").strip()

    @property
    def google_oauth_client_id(self) -> str:
        return os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()

    @property
    def google_oauth_client_secret(self) -> str:
        return os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()

    @property
    def google_redirect_uri(self) -> str:
        return os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8501/Inbox_Agent").strip()

    @property
    def groq_api_key(self) -> str:
        return os.getenv("GROQ_API_KEY", "").strip()

    @property
    def gemini_api_key(self) -> str:
        return os.getenv("GEMINI_API_KEY", "").strip()


_global_settings = Settings()


def get_settings() -> Settings:
    """Return application settings instance."""
    return _global_settings
