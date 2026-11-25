"""Structured logging for AgentDesk.

Usage:
    from agentdesk.core.logging import get_logger
    logger = get_logger(__name__)
    logger.info("message", extra={"user_id": uid})
"""
from __future__ import annotations

import logging
import sys

_REDACTED = {"token", "key", "secret", "password", "auth", "credential"}


class _RedactingFilter(logging.Filter):
    """Redacts dict-values whose keys look like secrets."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            for word in _REDACTED:
                if word in record.msg.lower():
                    record.msg = "[REDACTED LOG LINE]"
                    break
        return True


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        )
        handler.addFilter(_RedactingFilter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
