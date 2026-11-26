"""Email summarization, thread digest grouping, and Save-to-Library integration."""
from __future__ import annotations

import concurrent.futures
import datetime
import json
import re
from typing import Any

from agentdesk.core.config import DEMO_MODE, GROQ_API_KEY, HF_API_TOKEN, get_model_config
from agentdesk.core.logging import get_logger
from agentdesk.data.library_repo import LibraryRepository
from agentdesk.mail.base import MailMessage
from agentdesk.mail.parser import delimit_untrusted_email

logger = get_logger(__name__)


def generate_mail_summary(message: MailMessage) -> str:
    """Generate concise, actionable executive summary for an individual email."""
    clean_sender = message.sender.split("<")[0].replace('"', '').strip() or message.sender
    
    if DEMO_MODE and not GROQ_API_KEY and (not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder")):
        return f"{message.subject} from {clean_sender} — {message.snippet[:120]}..."

    prompt = (
        "You are an executive inbox assistant. Summarize the following email in ONE concise, highly actionable sentence. "
        "Explicitly state WHO sent it, WHAT they communicated or requested, and any DEADLINE or required ACTION.\n\n"
        f"From: {message.sender}\n"
        f"Subject: {message.subject}\n"
        f"Body:\n{delimit_untrusted_email(message.body_text[:1500])}\n\n"
        "One-liner summary:"
    )

    try:
        from agentdesk.library.summarizer import _call_llm
        summary = _call_llm(prompt, system_prompt="You are AgentDesk Inbox Assistant. Summarize in one sentence.")
        if summary and len(summary.strip()) > 5:
            clean = summary.strip().replace('"', '').replace('One-liner summary:', '').strip()
            return clean
    except Exception as exc:
        logger.debug("LLM email summary failed: %s", exc)

    return message.snippet[:120] + "..." if message.snippet else message.subject


def analyze_email(message: MailMessage) -> dict[str, Any]:
    """Generate comprehensive structured analysis: category, executive takeaway, action items, deadline, and suggested reply."""
    clean_sender = message.sender.split("<")[0].replace('"', '').strip() or message.sender

    text_check = f"{message.subject} {message.snippet}".lower()
    default_cat = "🟢 FYI / Updates"
    if any(w in text_check for w in ["deadline", "urgent", "due", "final", "asap", "immediate", "action required"]):
        default_cat = "🔴 Urgent & Deadline"
    elif any(w in text_check for w in ["interview", "meeting", "review", "schedule", "reply", "submit", "please", "can you"]):
        default_cat = "🟡 Action Required"

    res: dict[str, Any] = {
        "id": message.id,
        "subject": message.subject,
        "sender": message.sender,
        "clean_sender": clean_sender,
        "date": message.date,
        "category": default_cat,
        "summary": generate_mail_summary(message),
        "action_items": [],
        "deadline": None,
        "suggested_reply": f"Hi {clean_sender},\n\nThank you for reaching out regarding \"{message.subject}\". I have received your message and will review the details shortly.\n\nBest regards,",
        "key_points": [message.snippet[:140]] if message.snippet else [],
    }

    # If LLM is available, extract deep structured fields
    if not (DEMO_MODE and not GROQ_API_KEY):
        prompt = (
            "Analyze the following email and return a JSON object with:\n"
            "- \"category\": One of [\"🔴 Urgent & Deadline\", \"🟡 Action Required\", \"📋 Meeting\", \"📢 Announcement\", \"🟢 FYI / Updates\"]\n"
            "- \"summary\": A clear, actionable 1-2 sentence executive summary.\n"
            "- \"action_items\": List of strings (specific tasks or responses requested from the recipient, or [] if none).\n"
            "- \"deadline\": Extracted deadline date/time string, or null if none.\n"
            "- \"suggested_reply\": A polite, professional, and context-specific draft reply ready to be sent (2-4 sentences).\n"
            "- \"key_points\": List of 2-3 brief bullet points explaining the background or details.\n\n"
            f"Sender: {message.sender}\n"
            f"Subject: {message.subject}\n"
            f"Body:\n{delimit_untrusted_email(message.body_text[:2000])}\n\n"
            "Return ONLY the valid JSON object without markdown formatting or codeblocks."
        )
        try:
            from agentdesk.library.summarizer import _call_llm
            raw = _call_llm(prompt, system_prompt="You are an expert executive email analyst. Output valid JSON only.")
            if raw:
                clean_json = re.sub(r"^```json\s*", "", raw.strip(), flags=re.IGNORECASE)
                clean_json = re.sub(r"```$", "", clean_json.strip())
                parsed = json.loads(clean_json.strip())
                if isinstance(parsed, dict):
                    if parsed.get("category"):
                        res["category"] = parsed["category"]
                    if parsed.get("summary"):
                        res["summary"] = parsed["summary"]
                    if isinstance(parsed.get("action_items"), list) and parsed["action_items"]:
                        res["action_items"] = parsed["action_items"]
                    if parsed.get("deadline"):
                        res["deadline"] = parsed["deadline"]
                    if parsed.get("suggested_reply"):
                        res["suggested_reply"] = parsed["suggested_reply"]
                    if isinstance(parsed.get("key_points"), list) and parsed["key_points"]:
                        res["key_points"] = parsed["key_points"]
        except Exception as exc:
            logger.debug("Failed deep email analysis: %s", exc)

    return res


def generate_daily_digest(messages: list[MailMessage]) -> dict[str, Any]:
    """Group messages by priority and topic, generating a cohesive daily executive digest."""
    today_str = datetime.date.today().strftime("%B %d, %Y")
    if not messages:
        return {
            "title": f"Daily Email Digest ({today_str})",
            "content": f"# 📬 Daily Email Digest — {today_str}\n\nNo emails to display.",
            "count": 0,
            "urgent_count": 0,
            "action_count": 0,
            "fyi_count": 0,
            "analyzed_emails": [],
            "actions_list": [],
            "deadlines_list": [],
        }

    # Parallelize email analysis across 5 worker threads
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, len(messages))) as executor:
        analyzed_items = list(executor.map(analyze_email, messages))

    urgent_items: list[dict] = []
    action_items: list[dict] = []
    fyi_items: list[dict] = []

    for item in analyzed_items:
        cat = item.get("category", "")
        if "urgent" in cat.lower() or "deadline" in cat.lower() or item.get("deadline"):
            item["priority"] = "🔴 High / Deadline"
            urgent_items.append(item)
        elif "action" in cat.lower() or "meeting" in cat.lower() or item.get("action_items"):
            item["priority"] = "🟡 Action Required"
            action_items.append(item)
        else:
            item["priority"] = "🟢 FYI / Updates"
            fyi_items.append(item)

    digest_text_lines = [
        f"# 📬 Daily Email Digest — {today_str}",
        f"**Total Analyzed:** {len(messages)} | **🔴 Urgent / Deadlines:** {len(urgent_items)} | **🟡 Action Required:** {len(action_items)} | **🟢 FYI / Updates:** {len(fyi_items)}",
        "",
        "---",
        "",
    ]

    all_actions = [act for it in analyzed_items for act in it.get("action_items", [])]
    all_deadlines = [(it['subject'], it['deadline']) for it in analyzed_items if it.get('deadline')]

    if all_deadlines:
        digest_text_lines.append("### ⏰ High-Priority Deadlines Detected")
        for subj, dl in all_deadlines:
            digest_text_lines.append(f"- ⏳ **{dl}**: {subj}")
        digest_text_lines.append("")

    if all_actions:
        digest_text_lines.append("### 📋 Consolidated Action Checklist")
        for act in all_actions[:10]:
            digest_text_lines.append(f"- [ ] {act}")
        digest_text_lines.append("")

    # Sections (maintaining strict compatibility with test assertions '## 🔴 Urgent')
    digest_text_lines.append("## 🔴 Urgent & Deadlines")
    if urgent_items:
        for u in urgent_items:
            clean_s = u.get("clean_sender", u["sender"])
            digest_text_lines.append(f"### 📌 {u['subject']}")
            digest_text_lines.append(f"**From:** `{clean_s}` | **Date:** {u['date'][:10]}")
            digest_text_lines.append(f"**Executive Takeaway:** {u['summary']}")
            if u.get("action_items"):
                digest_text_lines.append(f"**Required Actions:** " + "; ".join(u["action_items"]))
            if u.get("deadline"):
                digest_text_lines.append(f"**Deadline:** ⚠️ `{u['deadline']}`")
            digest_text_lines.append("")
    else:
        digest_text_lines.append("*No urgent emails or deadlines pending.*  \n")

    digest_text_lines.append("## 🟡 Action Required & Meetings")
    if action_items:
        for a in action_items:
            clean_s = a.get("clean_sender", a["sender"])
            digest_text_lines.append(f"### 📌 {a['subject']}")
            digest_text_lines.append(f"**From:** `{clean_s}` | **Date:** {a['date'][:10]}")
            digest_text_lines.append(f"**Executive Takeaway:** {a['summary']}")
            if a.get("action_items"):
                digest_text_lines.append(f"**Required Actions:** " + "; ".join(a["action_items"]))
            digest_text_lines.append("")
    else:
        digest_text_lines.append("*No action-pending emails.*  \n")

    digest_text_lines.append("## 🟢 Informational & Updates")
    if fyi_items:
        for f in fyi_items:
            clean_s = f.get("clean_sender", f["sender"])
            digest_text_lines.append(f"- **{f['subject']}** (`{clean_s}`): {f['summary']}")
        digest_text_lines.append("")
    else:
        digest_text_lines.append("*No additional informational emails.*  \n")

    full_digest_markdown = "\n".join(digest_text_lines)

    return {
        "title": f"Daily Email Digest ({today_str})",
        "content": full_digest_markdown,
        "count": len(messages),
        "urgent_count": len(urgent_items),
        "action_count": len(action_items),
        "fyi_count": len(fyi_items),
        "analyzed_emails": analyzed_items,
        "actions_list": all_actions,
        "deadlines_list": all_deadlines,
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
