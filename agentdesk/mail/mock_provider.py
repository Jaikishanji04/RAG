"""Realistic mock mail provider for Demo Mode and offline test suites."""
from __future__ import annotations

from agentdesk.mail.base import MailFilter, MailMessage, MailProvider

MOCK_MAILS: list[dict] = [
    {
        "id": "mail-001",
        "thread_id": "th-001",
        "sender": "prof.sharma@university.edu",
        "recipient": "user@agentdesk.app",
        "subject": "CS402 Final Project Submission Deadline & Guidelines",
        "date": "2026-11-24T14:30:00Z",
        "snippet": "Please submit your completed code repository and PDF report by Dec 3, 2026 at 11:59 PM...",
        "body_text": (
            "Dear Students,\n\n"
            "This is a formal reminder that the CS402 Final Project submission deadline is Dec 3, 2026 at 11:59 PM.\n"
            "Late submissions will receive a 10% penalty per day. Ensure your GitHub repo is accessible.\n"
            "Office hours on Thursday 3-5 PM for final doubts.\n\n"
            "Best regards,\nProf. Sharma"
        ),
        "is_unread": True,
        "has_attachments": True,
        "labels": ["INBOX", "UNREAD", "Academic"],
    },
    {
        "id": "mail-002",
        "thread_id": "th-002",
        "sender": "billing@state-electric.com",
        "recipient": "user@agentdesk.app",
        "subject": "Electricity Bill Due Notice - Account #88921",
        "date": "2026-11-24T09:15:00Z",
        "snippet": "Your electricity bill for the month of November ($142.50) is due on Nov 29, 2026...",
        "body_text": (
            "Dear Customer,\n\n"
            "Your monthly electricity statement is now ready. Total amount due: $142.50.\n"
            "Due date: November 29, 2026.\n"
            "Avoid disconnection by paying before the due date via our online portal.\n\n"
            "State Electric Billing Dept."
        ),
        "is_unread": True,
        "has_attachments": False,
        "labels": ["INBOX", "UNREAD", "Bills"],
    },
    {
        "id": "mail-003",
        "thread_id": "th-003",
        "sender": "hiring@deepmind-labs.com",
        "recipient": "user@agentdesk.app",
        "subject": "Interview Invitation: Senior AI Research Engineer",
        "date": "2026-11-23T18:00:00Z",
        "snippet": "We reviewed your application and would like to invite you for a 45-minute technical discussion...",
        "body_text": (
            "Hi there,\n\n"
            "Thank you for applying for the Senior AI Research Engineer position at DeepMind Labs.\n"
            "We were very impressed by your background. We would love to schedule a 45-minute interview next week.\n"
            "Please reply with your availability on Tuesday or Wednesday afternoon.\n\n"
            "Kind regards,\nDeepMind Recruiting"
        ),
        "is_unread": False,
        "has_attachments": False,
        "labels": ["INBOX", "Career"],
    },
    {
        "id": "mail-004",
        "thread_id": "th-004",
        "sender": "dev-lead@techcorp.io",
        "recipient": "user@agentdesk.app",
        "subject": "Urgent: Sprint Planning and Architecture Review meeting tomorrow 10 AM",
        "date": "2026-11-24T11:00:00Z",
        "snippet": "Sprint planning moved to tomorrow 10:00 AM UTC. Please review the attached PR before then...",
        "body_text": (
            "Team,\n\n"
            "We need to finalize the v2 release architecture. We have a meeting tomorrow at 10:00 AM UTC.\n"
            "Please review the PR and come with any questions.\n\n"
            "Thanks,\nAlex"
        ),
        "is_unread": True,
        "has_attachments": True,
        "labels": ["INBOX", "UNREAD", "Work"],
    },
    {
        "id": "mail-005",
        "thread_id": "th-005",
        "sender": "digest@pythonweekly.com",
        "recipient": "user@agentdesk.app",
        "subject": "Python Weekly - Issue 650: High-Performance RAG in Python 3.14",
        "date": "2026-11-22T08:00:00Z",
        "snippet": "Articles, projects and upcoming releases in the Python community...",
        "body_text": (
            "Welcome to Issue 650 of Python Weekly!\n\n"
            "Top stories this week:\n"
            "- Accelerating vector search with pgvector and HNSW\n"
            "- Running agentic tool-calling with Qwen2.5\n"
            "- Best practices for multipage Streamlit applications\n\n"
            "Cheers,\nPython Weekly Team"
        ),
        "is_unread": False,
        "has_attachments": False,
        "labels": ["INBOX", "Newsletters"],
    },
]


class MockMailProvider(MailProvider):
    """Simulates real mail provider with sample emails for demo mode and offline testing."""

    def search(self, filters: MailFilter) -> list[MailMessage]:
        results: list[MailMessage] = []
        for m in MOCK_MAILS:
            # Unread filter
            if filters.is_unread is not None and m["is_unread"] != filters.is_unread:
                continue
            # Attachment filter
            if filters.has_attachment is not None and m["has_attachments"] != filters.has_attachment:
                continue
            # Sender filter
            if filters.from_sender and filters.from_sender.lower() not in m["sender"].lower():
                continue
            # Subject filter
            if filters.subject and filters.subject.lower() not in m["subject"].lower():
                continue
            # General keyword query
            if filters.query:
                q = filters.query.lower()
                in_sub = q in m["subject"].lower()
                in_body = q in m["body_text"].lower()
                in_sender = q in m["sender"].lower()
                if not (in_sub or in_body or in_sender):
                    continue

            results.append(
                MailMessage(
                    id=m["id"],
                    thread_id=m["thread_id"],
                    sender=m["sender"],
                    recipient=m["recipient"],
                    subject=m["subject"],
                    date=m["date"],
                    snippet=m["snippet"],
                    body_text=m["body_text"],
                    is_unread=m["is_unread"],
                    has_attachments=m["has_attachments"],
                    labels=m["labels"],
                )
            )

        return results[: filters.max_results]

    def get_message(self, message_id: str) -> MailMessage | None:
        for m in MOCK_MAILS:
            if m["id"] == message_id:
                return MailMessage(
                    id=m["id"],
                    thread_id=m["thread_id"],
                    sender=m["sender"],
                    recipient=m["recipient"],
                    subject=m["subject"],
                    date=m["date"],
                    snippet=m["snippet"],
                    body_text=m["body_text"],
                    is_unread=m["is_unread"],
                    has_attachments=m["has_attachments"],
                    labels=m["labels"],
                )
        return None

    def list_unread(self, max_results: int = 10) -> list[MailMessage]:
        return self.search(MailFilter(is_unread=True, max_results=max_results))

    def get_provider_name(self) -> str:
        return "mock"
