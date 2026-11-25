"""Basic Phase 1 tests — run offline in demo mode."""
from __future__ import annotations
import os, sys
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("SUPABASE_URL", "https://placeholder.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "sb_publishable_placeholder")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "sb_secret_placeholder")
os.environ.setdefault("SUPABASE_DB_URL", "postgresql://postgres:placeholder@db.placeholder.supabase.co:5432/postgres")
os.environ.setdefault("SUPABASE_BUCKET", "user-files")
os.environ.setdefault("HF_API_TOKEN", "hf_placeholder")
os.environ.setdefault("FERNET_KEY", "IxJc9WMVcClN5OtEX0IB-EPM-8hBRwOO6pWbauWlqew=")
os.environ.setdefault("APP_SECRET_KEY", "6cfb95a297d41ba448b296e938b149152d04e5132a4e12b39e5d68767a95376a")

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))


def test_config_loads():
    from agentdesk.core.config import DEMO_MODE, SUPABASE_URL
    assert DEMO_MODE is True
    assert "supabase" in SUPABASE_URL


def test_model_config():
    from agentdesk.core.config import get_model_config
    cfg = get_model_config()
    assert "llm" in cfg
    assert "embeddings" in cfg
    assert cfg["embeddings"]["dimensions"] == 1024


def test_encrypt_decrypt():
    from agentdesk.core.security import encrypt, decrypt
    secret = "my-refresh-token-123"
    token = encrypt(secret)
    assert token != secret
    assert decrypt(token) == secret


def test_quota_config():
    from agentdesk.core.config import get_quota_config
    q = get_quota_config()
    assert q["max_file_size_mb"] > 0
    assert q["max_storage_mb"] > 0
