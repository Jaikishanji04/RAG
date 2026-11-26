"""Gmail API provider implementation with OAuth 2.0 (read-only scopes)."""
from __future__ import annotations

import base64
import json
import os
import tempfile
from typing import Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from agentdesk.core.config import (
    GOOGLE_OAUTH_CLIENT_ID,
    GOOGLE_OAUTH_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
)
from agentdesk.core.logging import get_logger
from agentdesk.mail.base import MailFilter, MailMessage, MailProvider
from agentdesk.mail.parser import clean_email_body

logger = get_logger(__name__)

# STRICT READ-ONLY SCOPES (No send, delete, or modify permissions)
GMAIL_READONLY_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "openid",
]

# Cache verifiers by state so token exchange restores matching PKCE verifier across redirects
_OAUTH_CODE_VERIFIERS: dict[str, str] = {}
_VERIFIER_STORE_PATH = os.path.join(tempfile.gettempdir(), "agentdesk_oauth_verifiers.json")


def _save_verifier(state: str, verifier: str) -> None:
    _OAUTH_CODE_VERIFIERS[state] = verifier
    try:
        data: dict[str, str] = {}
        if os.path.exists(_VERIFIER_STORE_PATH):
            with open(_VERIFIER_STORE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        data[state] = verifier
        # Keep only last 20 states
        if len(data) > 20:
            keys = list(data.keys())[-20:]
            data = {k: data[k] for k in keys}
        with open(_VERIFIER_STORE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


def _pop_verifier(state: str) -> str | None:
    val = _OAUTH_CODE_VERIFIERS.pop(state, None)
    if val:
        return val
    try:
        if os.path.exists(_VERIFIER_STORE_PATH):
            with open(_VERIFIER_STORE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            val = data.pop(state, None)
            with open(_VERIFIER_STORE_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f)
            return val
    except Exception:
        pass
    return None


def get_gmail_oauth_flow(state: str | None = None) -> Flow:
    """Create Google OAuth Flow instance configured with web client credentials."""
    client_config = {
        "web": {
            "client_id": GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": GOOGLE_OAUTH_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [GOOGLE_REDIRECT_URI],
        }
    }
    flow = Flow.from_client_config(
        client_config,
        scopes=GMAIL_READONLY_SCOPES,
        state=state,
    )
    flow.redirect_uri = GOOGLE_REDIRECT_URI
    return flow


def get_gmail_auth_url(state: str | None = None) -> tuple[str, str]:
    """Generate authorization URL and state token.
    
    Returns (auth_url, state).
    """
    flow = get_gmail_oauth_flow(state=state)
    auth_url, returned_state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent", # Force refresh_token on consent
    )
    if flow.code_verifier and returned_state:
        _save_verifier(returned_state, flow.code_verifier)
    return auth_url, returned_state


def exchange_code_for_tokens(code: str, state: str | None = None, code_verifier: str | None = None) -> dict[str, Any]:
    """Exchange OAuth authorization code for access and refresh tokens."""
    flow = get_gmail_oauth_flow(state=state)
    verifier = code_verifier or (state and _pop_verifier(state))
    if verifier:
        flow.code_verifier = verifier
    flow.fetch_token(code=code)
    creds = flow.credentials

    # Fetch user info using userinfo
    from googleapiclient.discovery import build
    oauth2_service = build("oauth2", "v2", credentials=creds)
    user_info = oauth2_service.userinfo().get().execute()
    email = user_info.get("email", "")
    name = user_info.get("name", "")
    picture = user_info.get("picture", "")

    return {
        "access_token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes or []),
        "email": email,
        "name": name,
        "picture": picture,
    }


class GmailProvider(MailProvider):
    """Production Gmail provider using Gmail REST API with read-only scopes."""

    def __init__(self, refresh_token: str, user_id: str) -> None:
        self.user_id = user_id
        self.last_error: str | None = None
        self.creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=GOOGLE_OAUTH_CLIENT_ID,
            client_secret=GOOGLE_OAUTH_CLIENT_SECRET,
            scopes=GMAIL_READONLY_SCOPES,
        )
        self.service = build("gmail", "v1", credentials=self.creds, cache_discovery=False)

    def _build_query_string(self, filters: MailFilter) -> str:
        parts: list[str] = []
        if filters.is_unread:
            parts.append("is:unread")
        if filters.has_attachment:
            parts.append("has:attachment")
        if filters.from_sender:
            parts.append(f"from:{filters.from_sender}")
        if filters.to_recipient:
            parts.append(f"to:{filters.to_recipient}")
        if filters.subject:
            parts.append(f"subject:{filters.subject}")
        if filters.newer_than_days:
            parts.append(f"newer_than:{filters.newer_than_days}d")
        if filters.query:
            parts.append(filters.query)

        return " ".join(parts).strip()

    def search(self, filters: MailFilter) -> list[MailMessage]:
        self.last_error = None
        query = self._build_query_string(filters)
        max_res = min(filters.max_results, 25)

        try:
            resp = self.service.users().messages().list(
                userId="me",
                q=query if query else None,
                maxResults=max_res,
            ).execute()
        except Exception as exc:
            logger.error("Gmail list API failed: %s", exc)
            err_str = str(exc)
            if "accessNotConfigured" in err_str or "has not been used in project" in err_str:
                self.last_error = (
                    "Gmail API is not enabled in your Google Cloud project yet. "
                    "Enable it at https://console.developers.google.com/apis/api/gmail.googleapis.com/overview?project=97649048954 and retry."
                )
            else:
                self.last_error = f"Gmail API error: {exc}"
            return []

        message_summaries = resp.get("messages", [])
        messages: list[MailMessage] = []

        for m in message_summaries:
            msg = self.get_message(m["id"])
            if msg:
                messages.append(msg)

        return messages

    def get_message(self, message_id: str) -> MailMessage | None:
        try:
            raw = self.service.users().messages().get(
                userId="me",
                id=message_id,
                format="full",
            ).execute()
        except Exception as exc:
            logger.error("Failed to get message %s: %s", message_id, exc)
            return None

        # Parse headers
        headers = {h["name"].lower(): h["value"] for h in raw.get("payload", {}).get("headers", [])}
        sender = headers.get("from", "Unknown Sender")
        recipient = headers.get("to", "")
        subject = headers.get("subject", "No Subject")
        date = headers.get("date", "")
        snippet = raw.get("snippet", "")
        labels = raw.get("labelIds", [])
        is_unread = "UNREAD" in labels

        # Extract plain text or html body
        body_text = ""
        payload = raw.get("payload", {})

        def _extract_parts(part: dict) -> str:
            mime = part.get("mimeType", "")
            body = part.get("body", {})
            data_b64 = body.get("data", "")

            if data_b64 and mime in ["text/plain", "text/html"]:
                decoded = base64.urlsafe_b64decode(data_b64.encode("ASCII")).decode("utf-8", errors="ignore")
                return clean_email_body(decoded, is_html=(mime == "text/html"))

            sub_parts = part.get("parts", [])
            for sp in sub_parts:
                res = _extract_parts(sp)
                if res:
                    return res
            return ""

        body_text = _extract_parts(payload) or snippet

        has_attachments = any(p.get("filename") for p in payload.get("parts", []))

        return MailMessage(
            id=message_id,
            thread_id=raw.get("threadId", message_id),
            sender=sender,
            recipient=recipient,
            subject=subject,
            date=date,
            snippet=snippet,
            body_text=body_text,
            is_unread=is_unread,
            has_attachments=has_attachments,
            labels=labels,
        )

    def list_unread(self, max_results: int = 10) -> list[MailMessage]:
        return self.search(MailFilter(is_unread=True, max_results=max_results))

    def get_provider_name(self) -> str:
        return "gmail"
