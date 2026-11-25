"""Encryption helpers for storing OAuth refresh tokens.

Uses Fernet symmetric encryption. The key comes from FERNET_KEY env var.
"""
from __future__ import annotations

from agentdesk.core.config import FERNET_KEY
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def _get_fernet():
    if not FERNET_KEY:
        raise OSError(
            "FERNET_KEY is not set. Run scripts/generate_keys.py and add it to .env"
        )
    from cryptography.fernet import Fernet
    return Fernet(FERNET_KEY.encode())


def encrypt(plaintext: str) -> str:
    """Encrypt a string and return a base64 token."""
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    """Decrypt a Fernet token back to plaintext."""
    return _get_fernet().decrypt(token.encode()).decode()
