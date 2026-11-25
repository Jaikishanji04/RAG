"""Base dataclasses and abstract interface for email providers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MailFilter:
    """Standardized search filters for querying mail across providers."""
    query: str | None = None
    from_sender: str | None = None
    to_recipient: str | None = None
    subject: str | None = None
    label: str | None = None
    is_unread: bool | None = None
    has_attachment: bool | None = None
    date_from: str | None = None
    date_to: str | None = None
    newer_than_days: int | None = None
    max_results: int = 10


@dataclass
class MailMessage:
    """Standardized email representation with sanitized body."""
    id: str
    thread_id: str
    sender: str
    recipient: str
    subject: str
    date: str
    snippet: str
    body_text: str
    is_unread: bool = False
    has_attachments: bool = False
    labels: list[str] = field(default_factory=list)
    attachments: list[dict[str, Any]] = field(default_factory=list)


class MailProvider(ABC):
    """Abstract Mail Provider contract.
    
    The Agent interacts solely with this interface, remaining agnostic to whether
    Gmail, Outlook, or a Mock provider is serving the request.
    """

    @abstractmethod
    def search(self, filters: MailFilter) -> list[MailMessage]:
        """Search messages matching criteria."""

    @abstractmethod
    def get_message(self, message_id: str) -> MailMessage | None:
        """Fetch single full message by ID."""

    @abstractmethod
    def list_unread(self, max_results: int = 10) -> list[MailMessage]:
        """Convenience method to list unread messages."""

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return provider identifier ('gmail', 'outlook', 'mock')."""
