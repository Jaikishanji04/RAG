"""Email sanitization, HTML stripping, signature removal, and security delimiting."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

SIGNATURE_PATTERNS = [
    r"(?m)^--\s*$",                             # Standard RFC signature delimiter
    r"(?m)^Sent from my (iPhone|Galaxy|Android|iPad)",
    r"(?m)^Get Outlook for (iOS|Android)",
    r"(?m)^Thanks and regards,?\s*$",
    r"(?m)^Best regards,?\s*$",
    r"(?m)^Warm regards,?\s*$",
    r"(?m)^Sincerely,?\s*$",
    r"(?m)^Cheers,?\s*$",
]

QUOTED_REPLY_PATTERNS = [
    r"(?m)^On .+ wrote:\s*$",                  # Standard client quote header
    r"(?m)^From: .+\nSent: .+\nTo: .+\nSubject:",# Outlook forward/reply header
    r"(?m)^>.*$",                               # Standard quote line
]


def strip_html(html_content: str) -> str:
    """Convert HTML email body into clean plain text."""
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "html.parser")
    # Remove script and style elements
    for script_or_style in soup(["script", "style", "meta", "noscript"]):
        script_or_style.decompose()

    text = soup.get_text(separator="\n")
    # Collapse multiple blank lines
    lines = [line.strip() for line in text.splitlines()]
    clean_text = "\n".join(line for line in lines if line)
    return clean_text


def strip_signatures_and_quotes(text: str) -> str:
    """Strip email signatures and long quoted replies to save context tokens."""
    cleaned = text
    # Cut off at first matching signature delimiter
    for pattern in SIGNATURE_PATTERNS:
        match = re.search(pattern, cleaned, re.IGNORECASE)
        if match:
            cleaned = cleaned[: match.start()].strip()

    # Remove quoted replies
    for pattern in QUOTED_REPLY_PATTERNS:
        cleaned = re.sub(pattern, "", cleaned)

    # Clean redundant whitespace
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def clean_email_body(raw_body_or_html: str, is_html: bool = False) -> str:
    """Full email text sanitization pipeline."""
    if is_html or "<html" in raw_body_or_html.lower() or "<div" in raw_body_or_html.lower():
        text = strip_html(raw_body_or_html)
    else:
        text = raw_body_or_html

    return strip_signatures_and_quotes(text)


def delimit_untrusted_email(content: str) -> str:
    """Enclose email text in explicit security tags to prevent prompt injection."""
    sanitized = content.replace("</untrusted_email_content>", "")
    return f"<untrusted_email_content>\n{sanitized}\n</untrusted_email_content>"
