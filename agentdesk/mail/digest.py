"""Email summarization, thread digest grouping, and Save-to-Library integration."""
from __future__ import annotations

import datetime
from typing import Any

from agentdesk.core.config import DEMO_MODE, HF_API_TOKEN, get_model_config
from agentdesk.core.logging import get_logger
from agentdesk.data.library_repo import LibraryRepository
from agentdesk.mail.base import MailMessage
from agentdesk.mail.parser import delimit_untrusted_email

logger = get_logger(__name__)


def generate_mail_summary(message: MailMessage) -> str:
    """Generate concise one-liner summary for an individual email."""
    if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
        return f"{message.subject} from {message.sender.split('<')[0].strip()} — {message.snippet[:100]}..."

    from huggingface_hub import InferenceClient
    models = get_model_config()["llm"]
    model_name = models.get("primary", "Qwen/Qwen2.5-72B-Instruct")
    client = InferenceClient(token=HF_API_TOKEN, timeout=30)

    prompt = (
        "Summarize the following email in ONE concise, actionable sentence. "
        "Highlight any deadlines, requested actions, or key updates.\n\n"
        f"Subject: {message.subject}\n"
        f"Sender: {message.sender}\n"
        f"Body:\n{delimit_untrusted_email(message.body_text[:1200])}\n\n"
        "One-liner summary:"
    )

    try:
        resp = client.chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model=model_name,
            max_tokens=100,
            temperature=0.1,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as exc:
        logger.warning("Summary generation failed: %s", exc)
        return message.snippet[:120] + "..."


def generate_daily_digest(messages: list[MailMessage]) -> dict[str, Any]:
    """Group messages by priority and topic, generating a cohesive daily executive digest."""
    if not messages:
        return {"summary": "No messages found.", "topics": [], "count": 0}

    # Group messages by topic / priority
    urgent_items: list[dict] = []
    action_items: list[dict] = []
    fyi_items: list[dict] = []

    for m in messages:
        text = f"{m.subject} {m.snippet}".lower()
        item = {
            "id": m.id,
            "subject": m.subject,
            "sender": m.sender,
            "date": m.date,
            "summary": generate_mail_summary(m),
        }
        if any(w in text for w in ["deadline", "urgent", "due", "final", "asap"]):
            item["priority"] = "🔴 High / Deadline"
            urgent_items.append(item)
        elif any(w in text for w in ["interview", "meeting", "review", "schedule", "reply"]):
            item["priority"] = "🟡 Action Required"
            action_items.append(item)
        else:
            item["priority"] = "🟢 FYI / Updates"
            fyi_items.append(item)

    today_str = datetime.date.today().strftime("%B %d, %Y")
    digest_text_lines = [
        f"# 📬 Daily Email Digest — {today_str}",
        f"**Total Emails Analyzed:** {len(messages)}",
        "",
    ]

    if urgent_items:
        digest_text_lines.append("## 🔴 Urgent & Deadlines")
        for u in urgent_items:
            digest_text_lines.append(f"- **{u['subject']}** (From: `{u['sender']}`)  \n  *{u['summary']}*")
        digest_text_lines.append("")

    if action_items:
        digest_text_lines.append("## 🟡 Action Required & Meetings")
        for a in action_items:
            digest_text_lines.append(f"- **{a['subject']}** (From: `{a['sender']}`)  \n  *{a['summary']}*")
        digest_text_lines.append("")

    if fyi_items:
        digest_text_lines.append("## 🟢 Informational & Updates")
        for f in fyi_items:
            digest_text_lines.append(f"- **{f['subject']}** — *{f['summary']}*")
        digest_text_lines.append("")

    full_digest_markdown = "\n".join(digest_text_lines)

    return {
        "title": f"Daily Email Digest ({today_str})",
        "content": full_digest_markdown,
        "count": len(messages),
        "urgent_count": len(urgent_items),
        "action_count": len(action_items),
        "fyi_count": len(fyi_items),
    }


def save_digest_to_library(digest: dict[str, Any], user_id: str, user_jwt: str | None = None) -> dict[str, Any]:
    """Save an email digest directly into the user's personal Library."""
    lib_repo = LibraryRepository(user_jwt)
    title = digest.get("title", f"Email Digest - {datetime.date.today()}")
    content = digest.get("content", "")

    item = lib_repo.create_library_item(
        user_id=user_id,
        title=title,
        source_type="doc",
        page_count=digest.get("count", 1),
        language="English",
        tags=["email", "digest", "inbox"],
    )
    lib_repo.add_summary(item["id"], user_id, "detailed", content)
    lib_repo.add_summary(item["id"], user_id, "short", f"Daily digest summarizing {digest.get('count', 0)} emails.")

    return item
