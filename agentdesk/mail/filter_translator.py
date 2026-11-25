"""Natural language query to structured MailFilter and provider query syntax translator."""
from __future__ import annotations

import re

from agentdesk.mail.base import MailFilter


def translate_natural_language_query(nl_query: str) -> tuple[MailFilter, str]:
    """Parse natural language instruction into a MailFilter and provider-specific query string.
    
    Returns:
        (mail_filter: MailFilter, display_syntax: str)
    """
    q_lower = nl_query.lower().strip()
    mf = MailFilter()
    gmail_parts: list[str] = []

    # 1. Unread status
    if "unread" in q_lower:
        mf.is_unread = True
        gmail_parts.append("is:unread")

    # 2. Attachments
    if "attachment" in q_lower or "attached" in q_lower:
        mf.has_attachment = True
        gmail_parts.append("has:attachment")

    # 3. Newer than days / timeframes
    days_match = re.search(r"(\d+)\s*days?", q_lower)
    if "today" in q_lower:
        mf.newer_than_days = 1
        gmail_parts.append("newer_than:1d")
    elif "yesterday" in q_lower:
        mf.newer_than_days = 2
        gmail_parts.append("newer_than:2d")
    elif "week" in q_lower or "digest" in q_lower or "recent" in q_lower:
        mf.newer_than_days = 7
        gmail_parts.append("newer_than:7d")
    elif days_match:
        days = int(days_match.group(1))
        mf.newer_than_days = days
        gmail_parts.append(f"newer_than:{days}d")

    # 4. Sender extraction (e.g. "from prof", "from alice@domain.com")
    from_match = re.search(r"\bfrom\s+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}|[A-Za-z0-9_-]+)", nl_query, re.IGNORECASE)
    if from_match:
        sender_val = from_match.group(1).strip()
        # Avoid treating temporal words ("from today", "from yesterday", "from last week") as senders
        if sender_val.lower() not in ["today", "yesterday", "last", "this", "me", "now", "here", "week", "month"]:
            mf.from_sender = sender_val
            gmail_parts.append(f"from:{sender_val}")

    # 5. Subject extraction (e.g. "subject assignment", "about project")
    subj_match = re.search(r"(?:subject|about)\s+['\"]?([a-zA-Z0-9_\s-]+?)['\"]?(?:\s+in|\s+from|\s+last|$)", nl_query, re.IGNORECASE)
    if subj_match and not from_match:
        subj_val = subj_match.group(1).strip()
        mf.subject = subj_val
        gmail_parts.append(f"subject:{subj_val}")

    # 6. Max results
    limit_match = re.search(r"(?:last|top)\s*(\d+)", q_lower)
    if limit_match:
        mf.max_results = min(int(limit_match.group(1)), 25)
    else:
        mf.max_results = 10

    # 7. Topic / keyword query (extract residual key phrases)
    residual = q_lower
    for stop_phrase in [
        "show", "find", "search", "mails", "mail", "emails", "email", "messages", "message",
        "unread", "attachments", "attachment", "today", "yesterday", "last", "days", "day",
        "week", "month", "from", "related to", "about", "what needs my reply", "summarize",
        "summarise", "the", "with", "for", "and", "in", "get", "all", "please", "new",
        "recent", "latest", "inbox", "digest", "daily", "create", "check", "view", "list",
        "my", "any", "me",
    ]:
        residual = re.sub(rf"\b{stop_phrase}\b", " ", residual)

    if mf.from_sender:
        residual = re.sub(rf"\b{re.escape(mf.from_sender.lower())}\b", " ", residual)

    residual_words = [w for w in residual.split() if len(w) > 2]
    if residual_words and not mf.subject:
        keyword = " ".join(residual_words[:3])
        if keyword.strip():
            mf.query = keyword
            gmail_parts.append(keyword)

    # Fallback to general query if nothing specific parsed
    if not gmail_parts:
        gmail_parts.append("newer_than:14d")
        mf.newer_than_days = 14
        mf.query = nl_query.strip()

    display_syntax = " ".join(gmail_parts)
    return mf, display_syntax
