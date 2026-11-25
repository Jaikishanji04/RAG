"""Google Calendar API event creation and synchronization."""
from __future__ import annotations

import datetime
import uuid
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from agentdesk.core.config import (
    DEMO_MODE,
    GOOGLE_OAUTH_CLIENT_ID,
    GOOGLE_OAUTH_CLIENT_SECRET,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

CALENDAR_EVENTS_SCOPE = "https://www.googleapis.com/auth/calendar.events"


class GoogleCalendarSync:
    """Manages two-way event synchronization with Google Calendar."""

    def __init__(self, refresh_token: str | None = None) -> None:
        self.refresh_token = refresh_token
        self.service = None

        if refresh_token and not DEMO_MODE:
            try:
                creds = Credentials(
                    token=None,
                    refresh_token=refresh_token,
                    token_uri="https://oauth2.googleapis.com/token",
                    client_id=GOOGLE_OAUTH_CLIENT_ID,
                    client_secret=GOOGLE_OAUTH_CLIENT_SECRET,
                    scopes=[CALENDAR_EVENTS_SCOPE],
                )
                self.service = build("calendar", "v3", credentials=creds, cache_discovery=False)
            except Exception as exc:
                logger.warning("Failed to initialize Google Calendar client: %s", exc)
                self.service = None

    def create_calendar_event(self, deadline: dict[str, Any], calendar_id: str = "primary") -> str:
        """Create an event on Google Calendar for a confirmed deadline.
        
        Returns the generated event_id.
        """
        # Demo / Offline simulation
        if DEMO_MODE or not self.service:
            simulated_id = f"gcal_evt_{uuid.uuid4().hex[:12]}"
            logger.info("Simulated Google Calendar event created: %s", simulated_id)
            return simulated_id

        # Format start & end timestamps
        due_str = str(deadline.get("due_datetime", ""))
        try:
            # Parse datetime
            if "T" in due_str:
                dt_start = datetime.datetime.fromisoformat(due_str.replace("Z", "+00:00"))
            else:
                dt_start = datetime.datetime.fromisoformat(f"{due_str}T09:00:00")
        except Exception:
            dt_start = datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1)

        dt_end = dt_start + datetime.timedelta(hours=1)

        event_body = {
            "summary": f"[AgentDesk] {deadline.get('title', 'Deadline')}",
            "description": (
                f"Type: {deadline.get('type', 'Task').title()}\n"
                f"Priority: {deadline.get('priority', 'Medium').title()}\n"
                f"Extracted by AgentDesk.\n"
                f"Source context: \"{deadline.get('source_snippet', '')}\""
            ),
            "start": {
                "dateTime": dt_start.isoformat(),
                "timeZone": deadline.get("timezone", "UTC"),
            },
            "end": {
                "dateTime": dt_end.isoformat(),
                "timeZone": deadline.get("timezone", "UTC"),
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "popup", "minutes": 24 * 60}, # 24 hours before
                    {"method": "popup", "minutes": 60},      # 1 hour before
                ],
            },
        }

        try:
            created_event = self.service.events().insert(
                calendarId=calendar_id,
                body=event_body,
            ).execute()
            event_id = created_event.get("id", "")
            logger.info("Google Calendar event created successfully: %s", event_id)
            return event_id
        except Exception as exc:
            logger.error("Failed to insert Google Calendar event: %s", exc)
            raise RuntimeError(f"Google Calendar event creation failed: {exc}")

    def delete_calendar_event(self, event_id: str, calendar_id: str = "primary") -> bool:
        """Cancel / remove event from Google Calendar on undo."""
        if DEMO_MODE or not self.service:
            logger.info("Simulated Google Calendar event deleted: %s", event_id)
            return True

        try:
            self.service.events().delete(
                calendarId=calendar_id,
                eventId=event_id,
            ).execute()
            logger.info("Deleted Google Calendar event: %s", event_id)
            return True
        except Exception as exc:
            logger.warning("Could not delete Google Calendar event %s: %s", event_id, exc)
            return False
