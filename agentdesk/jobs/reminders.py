"""Approaching deadline checker and reminder notifications."""
from __future__ import annotations

import datetime
import smtplib
from email.mime.text import MIMEText
from typing import Any

from agentdesk.core.config import SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER
from agentdesk.core.logging import get_logger
from agentdesk.data.deadlines_repo import DeadlinesRepository

logger = get_logger(__name__)


def check_approaching_deadlines(user_id: str, offset_hours: int = 24) -> list[dict[str, Any]]:
    """Find confirmed deadlines due within the upcoming offset_hours window."""
    repo = DeadlinesRepository()
    confirmed = repo.get_user_deadlines(user_id, status="confirmed")

    now = datetime.datetime.now(datetime.UTC)
    threshold = now + datetime.timedelta(hours=offset_hours)

    approaching: list[dict[str, Any]] = []

    for d in confirmed:
        due_str = str(d.get("due_datetime", ""))
        try:
            if "T" in due_str:
                dt_due = datetime.datetime.fromisoformat(due_str.replace("Z", "+00:00"))
            else:
                dt_due = datetime.datetime.fromisoformat(f"{due_str}T23:59:00+00:00")
            if now <= dt_due <= threshold:
                approaching.append(d)
        except Exception:
            continue

    return approaching


def send_email_reminder(recipient_email: str, deadline: dict[str, Any]) -> bool:
    """Send reminder notification email via SMTP if configured."""
    if not (SMTP_HOST and SMTP_USER and SMTP_PASSWORD):
        logger.info("SMTP not configured. Skipping external email reminder.")
        return False

    title = deadline.get("title", "Upcoming Deadline")
    due = deadline.get("due_datetime", "Soon")
    priority = deadline.get("priority", "Medium")

    subject = f"🔔 Reminder: '{title}' is due soon!"
    body = (
        f"Hello,\n\n"
        f"This is an automated reminder from AgentDesk.\n\n"
        f"Task: {title}\n"
        f"Due Date: {due}\n"
        f"Priority: {priority.title()}\n\n"
        f"Best regards,\nAgentDesk Assistant"
    )

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = recipient_email

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
        logger.info("Sent email reminder for '%s' to %s", title, recipient_email)
        return True
    except Exception as exc:
        logger.warning("Failed to send SMTP email reminder: %s", exc)
        return False
