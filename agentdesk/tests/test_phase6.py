"""Comprehensive tests for Phase 6: Deadline Extraction, Pydantic Schema, and Calendar Sync."""
from __future__ import annotations

import datetime
import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

os.environ["DEMO_MODE"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agentdesk.calendar_sync.extractor import (
    DeadlineExtractionResult,
    DeadlineItem,
    extract_deadlines_from_email,
)
from agentdesk.calendar_sync.google_calendar import GoogleCalendarSync
from agentdesk.data.deadlines_repo import DeadlinesRepository
from agentdesk.jobs.reminders import check_approaching_deadlines
from agentdesk.mail.base import MailMessage


# ── Pydantic Schema Validation Tests ──────────────────────────────────────────
def test_deadline_item_valid_schema():
    item = DeadlineItem(
        title="CS402 Final Project Submission",
        type="assignment",
        due_datetime="2026-12-03T23:59:00",
        timezone="UTC",
        priority="high",
        source_mail_id="mail-001",
        source_snippet="deadline is Dec 3, 2026 at 11:59 PM",
        confidence=0.98,
    )
    assert item.title == "CS402 Final Project Submission"
    assert item.priority == "high"
    assert item.confidence == 0.98


def test_deadline_item_invalid_priority_fails():
    with pytest.raises(ValidationError):
        DeadlineItem(
            title="Invalid Task",
            type="assignment",
            due_datetime="2026-12-03T23:59:00",
            priority="super-critical", # Invalid, must be high/medium/low
            source_mail_id="mail-001",
            source_snippet="snippet",
        )


def test_deadline_extraction_result_container():
    result = DeadlineExtractionResult(deadlines=[
        DeadlineItem(
            title="Quiz 1",
            type="exam",
            due_datetime="2026-11-30T10:00:00",
            source_mail_id="m1",
            source_snippet="Quiz on Monday",
        )
    ])
    assert len(result.deadlines) == 1


# ── Extraction Pipeline Tests ─────────────────────────────────────────────────
def test_extract_deadlines_from_email():
    msg = MailMessage(
        id="mail-test-1",
        thread_id="th-1",
        sender="prof@university.edu",
        recipient="user@agentdesk.app",
        subject="CS402 Project Submission details",
        date="2026-11-24",
        snippet="Submit by Dec 3, 2026",
        body_text="Dear class, your CS402 assignment is due Dec 3, 2026 at 11:59 PM.",
    )
    deadlines = extract_deadlines_from_email(msg)
    assert len(deadlines) >= 1
    assert deadlines[0].type == "assignment"
    assert "CS402" in deadlines[0].title


# ── Deadlines Repository & Deduplication Tests ────────────────────────────────
def test_deadlines_repository_deduplication():
    repo = DeadlinesRepository()
    user_id = "user_deadline_test"

    item = DeadlineItem(
        title="Submit Tax Documents",
        type="bill",
        due_datetime="2026-12-15T18:00:00",
        source_mail_id="tax-mail-99",
        source_snippet="Submit by Dec 15",
    )

    # First insert -> is_new = True
    rec1, is_new1 = repo.save_deadline(user_id, item)
    assert is_new1 is True
    assert rec1["status"] == "pending"

    # Second insert with identical (source_mail_id, title, due_datetime) -> is_new = False
    rec2, is_new2 = repo.save_deadline(user_id, item)
    assert is_new2 is False
    assert rec1["id"] == rec2["id"]

    # Verify only 1 record exists in repository
    all_d = repo.get_user_deadlines(user_id, status="pending")
    assert len(all_d) == 1


def test_deadlines_status_transitions():
    repo = DeadlinesRepository()
    user_id = "user_status_test"

    item = DeadlineItem(
        title="Oral Exam Presentation",
        type="exam",
        due_datetime="2026-12-05T09:00:00",
        source_mail_id="exam-mail-101",
        source_snippet="Oral exam on Dec 5",
    )
    rec, _ = repo.save_deadline(user_id, item)
    deadline_id = rec["id"]

    # 1. Confirm with calendar event ID
    repo.confirm_deadline(deadline_id, user_id, calendar_event_id="gcal_evt_12345")
    confirmed = repo.get_user_deadlines(user_id, status="confirmed")
    assert len(confirmed) == 1
    assert confirmed[0]["calendar_event_id"] == "gcal_evt_12345"

    # 2. Undo confirmation -> returns to pending
    repo.undo_confirmation(deadline_id, user_id)
    pending = repo.get_user_deadlines(user_id, status="pending")
    assert len(pending) == 1
    assert pending[0]["calendar_event_id"] is None

    # 3. Dismiss
    repo.dismiss_deadline(deadline_id, user_id)
    dismissed = repo.get_user_deadlines(user_id, status="dismissed")
    assert len(dismissed) == 1


# ── Google Calendar Sync Simulation Tests ─────────────────────────────────────
def test_google_calendar_sync_simulation():
    gcal = GoogleCalendarSync() # Demo mode
    deadline_data = {
        "title": "Study Group Meeting",
        "type": "meeting",
        "due_datetime": "2026-12-01T15:00:00",
        "timezone": "UTC",
        "source_snippet": "Meeting at 3 PM",
    }
    event_id = gcal.create_calendar_event(deadline_data)
    assert event_id.startswith("gcal_evt_")

    deleted = gcal.delete_calendar_event(event_id)
    assert deleted is True


# ── Approaching Deadlines Checker Tests ───────────────────────────────────────
def test_check_approaching_deadlines():
    repo = DeadlinesRepository()
    user_id = "user_reminder_test"

    # Create a deadline due tomorrow
    tomorrow = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=12)).isoformat()
    item = DeadlineItem(
        title="Immediate Homework",
        type="assignment",
        due_datetime=tomorrow,
        source_mail_id="imm-1",
        source_snippet="due tomorrow",
    )
    rec, _ = repo.save_deadline(user_id, item)
    repo.confirm_deadline(rec["id"], user_id, calendar_event_id="gcal_test")

    approaching = check_approaching_deadlines(user_id, offset_hours=24)
    assert len(approaching) >= 1
    assert approaching[0]["title"] == "Immediate Homework"
