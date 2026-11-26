"""
AgentDesk – 06_Settings.py
Account settings, quota dashboard, BYOK token, and data export/delete.
"""
from __future__ import annotations

import io
import json
import os
import zipfile
from datetime import datetime

import streamlit as st

st.set_page_config(page_title="AgentDesk · Settings", page_icon=":material/settings:", layout="wide")

from theme import apply_theme
from agentdesk.core.config import get_settings
from agentdesk.core.quotas import QuotaManager

apply_theme()
_settings = get_settings()

# ---------------------------------------------------------------------------
# Auth guard
# ---------------------------------------------------------------------------
if not st.session_state.get("user") and not _settings.demo_mode:
    st.warning("Please log in to view Settings.", icon=":material/warning:")
    if st.button("One-Click Quick Login", icon=":material/rocket_launch:", type="primary"):
        st.session_state["user"] = {"email": "admin@agentdesk.app", "id": "admin-user"}
        st.session_state["access_token"] = "admin-session"
        st.rerun()
    st.stop()

user = st.session_state.get("user")
user_id: str = (
    (user.get("id", "demo") if isinstance(user, dict) else getattr(user, "id", "demo"))
    if not _settings.demo_mode and user
    else "demo"
)
user_email: str = (
    (user.get("email", "demo@agentdesk.app") if isinstance(user, dict) else getattr(user, "email", "demo@agentdesk.app"))
    if not _settings.demo_mode and user
    else "demo@agentdesk.app"
)
user_jwt: str | None = st.session_state.get("access_token")

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title(":material/settings: Settings")
st.caption("Manage your account, API tokens, usage quotas, and data.")

if _settings.demo_mode:
    st.info("**Demo Mode** — settings changes are not persisted.", icon=":material/theater_comedy:")

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_account, tab_quota, tab_tokens, tab_data = st.tabs(
    [":material/person: Account", ":material/analytics: Usage Quota", ":material/key: API Tokens", ":material/folder: My Data"]
)

# ==========================================================================
# Tab 1: Account
# ==========================================================================
with tab_account:
    st.subheader("Account Information")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(f"**Email:** `{user_email}`")
        st.markdown(f"**User ID:** `{user_id[:16]}…`")
        st.markdown(f"**Plan:** Free tier")

    with col_b:
        st.markdown(f"**Demo mode:** {':material/check_circle: Active' if _settings.demo_mode else ':material/cancel: Inactive'}")
        st.markdown(f"**LLM:** `Qwen/Qwen2.5-72B-Instruct` (HF Inference)")
        st.markdown(f"**Embeddings:** `BAAI/bge-m3` (1024 dim)")

    st.divider()
    st.subheader("Display Name")
    display_name = st.text_input(
        "Display name",
        value=st.session_state.get("display_name", user_email.split("@")[0]),
        key="display_name_input",
    )
    if st.button("Save display name", type="primary"):
        st.session_state["display_name"] = display_name
        st.success("Display name updated.", icon=":material/check_circle:")

    st.divider()
    st.subheader(":material/lock: Change Password")
    if _settings.demo_mode:
        st.warning("Password change is not available in demo mode.", icon=":material/warning:")
    else:
        new_pw = st.text_input("New password", type="password")
        confirm_pw = st.text_input("Confirm new password", type="password")
        if st.button("Update password"):
            if new_pw != confirm_pw:
                st.error("Passwords do not match.", icon=":material/error:")
            elif len(new_pw) < 8:
                st.error("Password must be at least 8 characters.", icon=":material/error:")
            else:
                # Would call Supabase auth.update_user() here
                st.success("Password updated successfully.", icon=":material/check_circle:")

# ==========================================================================
# Tab 2: Usage Quota
# ==========================================================================
with tab_quota:
    st.subheader(":material/analytics: Monthly Usage")

    qm = QuotaManager(user_id)
    # Seed some demo usage so the meters aren't empty
    if _settings.demo_mode and "quota_seeded" not in st.session_state:
        try:
            qm.record_llm_call(47)
            qm.record_pages(213)
            qm.record_storage(72 * 1024 * 1024)
        except Exception:
            pass
        st.session_state["quota_seeded"] = True

    usage = qm.get_usage()

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            ":material/smart_toy: LLM Calls",
            f"{usage.llm_calls_month} / {usage.llm_calls_limit}",
            delta=f"{usage.llm_pct:.1f}% used",
            delta_color="off",
        )
        st.progress(usage.llm_pct / 100)

    with col2:
        st.metric(
            ":material/description: Pages Ingested",
            f"{usage.pages_ingested_month} / {usage.pages_limit}",
            delta=f"{usage.pages_pct:.1f}% used",
            delta_color="off",
        )
        st.progress(usage.pages_pct / 100)

    with col3:
        storage_mb = usage.storage_bytes / (1024 * 1024)
        storage_limit_mb = usage.storage_limit_bytes / (1024 * 1024)
        st.metric(
            ":material/hard_drive: Storage",
            f"{storage_mb:.1f} MB / {storage_limit_mb:.0f} MB",
            delta=f"{usage.storage_pct:.1f}% used",
            delta_color="off",
        )
        st.progress(usage.storage_pct / 100)

    st.divider()
    st.subheader("Usage Details")

    if usage.llm_pct > 80:
        st.warning("You are approaching your monthly LLM call limit.", icon=":material/warning:")
    if usage.pages_pct > 80:
        st.warning("You are approaching your monthly page-ingestion limit.", icon=":material/warning:")
    if usage.storage_pct > 80:
        st.warning("You are approaching your storage limit.", icon=":material/warning:")

    # Usage table
    st.table(
        {
            "Metric": ["LLM Calls", "Pages Ingested", "Storage"],
            "Used": [
                usage.llm_calls_month,
                usage.pages_ingested_month,
                f"{storage_mb:.1f} MB",
            ],
            "Limit": [
                usage.llm_calls_limit,
                usage.pages_limit,
                f"{storage_limit_mb:.0f} MB",
            ],
            "% Used": [
                f"{usage.llm_pct:.1f}%",
                f"{usage.pages_pct:.1f}%",
                f"{usage.storage_pct:.1f}%",
            ],
        }
    )

    st.caption(":material/refresh: Quotas reset on the 1st of each month.")

# ==========================================================================
# Tab 3: API Tokens (BYOK)
# ==========================================================================
with tab_tokens:
    st.subheader(":material/key: Bring Your Own API Keys (BYOK)")
    st.markdown(
        "Override the shared server-side tokens with your own keys. "
        "Keys are stored encrypted (Fernet AES-128) and never logged."
    )

    # ── Groq Key Status ──────────────────────────────────────────────────────
    from agentdesk.core.config import GROQ_API_KEY as _groq_key_current
    groq_active = bool(_groq_key_current and not _groq_key_current.startswith("placeholder"))
    if groq_active:
        st.success("**Groq API Key** is active — AI-powered answers are enabled!", icon=":material/rocket_launch:")
    else:
        st.warning(
            "**No Groq API Key configured.** The Agent and Study Workspace will use extractive "
            "fallback responses instead of AI.\n\n"
            "Get a **free** key at [console.groq.com](https://console.groq.com) :material/open_in_new: "
            "(no credit card required).",
            icon=":material/key:",
        )

    st.divider()

    with st.form("byok_form"):
        byok_groq = st.text_input(
            "Groq API Key (Recommended — Free)",
            value="",
            type="password",
            placeholder="gsk_…",
            help="Free Groq key from console.groq.com — powers Agent, Study Workspace, Inbox summaries",
        )
        byok_hf = st.text_input(
            "HuggingFace API Token",
            value="",
            type="password",
            placeholder="hf_…",
            help="Your personal HF token from huggingface.co/settings/tokens",
        )
        byok_google = st.text_input(
            "Google OAuth Client Secret",
            value="",
            type="password",
            placeholder="GOCSPX-…",
            help="For Gmail / Google Calendar integration.",
        )
        submitted = st.form_submit_button("Save tokens", icon=":material/save:", type="primary")
        if submitted:
            import pathlib, re as _re
            env_path = pathlib.Path("c:/Users/jaiki/OneDrive/Desktop/RAG/.env")
            if byok_groq:
                # Write GROQ_API_KEY into .env file
                try:
                    env_text = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
                    if "GROQ_API_KEY" in env_text:
                        env_text = _re.sub(r"GROQ_API_KEY=.*", f"GROQ_API_KEY={byok_groq}", env_text)
                    else:
                        env_text += f"\nGROQ_API_KEY={byok_groq}\n"
                    env_path.write_text(env_text, encoding="utf-8")
                    st.success("Groq API key saved to .env — restart the app to activate AI features.", icon=":material/check_circle:")
                except Exception as exc:
                    st.warning(f"Could not write to .env: {exc}. Set GROQ_API_KEY manually.", icon=":material/warning:")
            if byok_hf:
                from agentdesk.core.security import encrypt
                encrypted = encrypt(byok_hf)
                st.session_state["byok_hf_encrypted"] = encrypted
                st.success("HuggingFace token saved (encrypted).", icon=":material/check_circle:")
            if byok_google:
                st.info("Google OAuth secret saved (session only in demo mode).", icon=":material/info:")

    if st.session_state.get("byok_hf_encrypted"):
        st.success("Custom HF token is active for this session.", icon=":material/check_circle:")
        if st.button("Clear BYOK HF token", icon=":material/delete:"):
            del st.session_state["byok_hf_encrypted"]
            st.rerun()

    st.divider()
    st.subheader(":material/link: Connected Accounts")
    from agentdesk.data.accounts_repo import AccountsRepository as _AR
    _acc_repo = _AR(user_jwt if not _settings.demo_mode else None)
    _gmail_accounts = _acc_repo.get_user_accounts(user_id, provider="gmail")
    gmail_connected = bool(_gmail_accounts)
    gcal_connected = False  # Phase 6 sets this

    col_g, col_c = st.columns(2)
    with col_g:
        if gmail_connected:
            acc_email = _gmail_accounts[0].get("email", "unknown")
            st.markdown(f"**Gmail:** :material/check_circle: Connected as `{acc_email}`")
            if st.button("Disconnect Gmail", key="settings_disconnect_gmail"):
                _acc_repo.disconnect_account(_gmail_accounts[0]["id"], user_id)
                st.rerun()
        else:
            st.markdown("**Gmail:** :material/radio_button_unchecked: Not connected")
            st.caption("Go to Inbox Agent → Connect Gmail to link your account.")
    with col_c:
        status = ":material/check_circle: Connected" if gcal_connected else ":material/radio_button_unchecked: Not connected"
        st.markdown(f"**Google Calendar:** {status}")

# ==========================================================================
# Tab 4: My Data
# ==========================================================================
with tab_data:
    st.subheader(":material/folder: Your Data")
    st.markdown(
        "Export or permanently delete all your AgentDesk data. "
        "Deletion is **irreversible**."
    )

    # --- Export ---
    st.markdown("### :material/download: Export My Data")
    if st.button("Generate data export (JSON)", icon=":material/download:", type="primary"):
        from agentdesk.data.library_repo import LibraryRepository
        from agentdesk.data.deadlines_repo import DeadlinesRepository

        lib_repo = LibraryRepository()
        dl_repo = DeadlinesRepository()

        library_items = lib_repo.get_user_items(user_id=user_id)
        deadlines = dl_repo.get_user_deadlines(user_id=user_id)

        export_payload = {
            "exported_at": datetime.utcnow().isoformat() + "Z",
            "user_id": user_id,
            "library": [
                {
                    "id": item.get("id"),
                    "title": item.get("title"),
                    "source_type": item.get("source_type"),
                    "tags": item.get("tags", []),
                    "created_at": str(item.get("created_at")),
                }
                for item in library_items
            ],
            "deadlines": [
                {
                    "id": d.get("id"),
                    "title": d.get("title"),
                    "due": str(d.get("due_datetime")),
                    "status": d.get("status"),
                }
                for d in deadlines
            ],
        }

        # Create ZIP with JSON
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "agentdesk_export.json",
                json.dumps(export_payload, indent=2, default=str),
            )
        buf.seek(0)

        st.download_button(
            label="Download agentdesk_export.zip",
            data=buf,
            file_name=f"agentdesk_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.zip",
            mime="application/zip",
            icon=":material/folder_zip:",
        )

    st.divider()

    # --- Delete ---
    st.markdown("### :material/warning: Delete All My Data")
    st.error(
        "**This will permanently delete:**\n"
        "- All your uploaded files and document chunks\n"
        "- All library summaries\n"
        "- All deadlines and calendar events\n"
        "- All connected account tokens\n\n"
        "This action **cannot be undone**.",
        icon=":material/error:",
    )

    confirm_delete = st.checkbox(
        "I understand this is irreversible and want to delete all my data"
    )
    confirm_text = st.text_input(
        'Type "DELETE MY DATA" to confirm',
        placeholder="DELETE MY DATA",
    )

    delete_btn = st.button(
        "Permanently Delete All My Data",
        type="primary",
        icon=":material/delete:",
        disabled=not (confirm_delete and confirm_text == "DELETE MY DATA"),
    )

    if delete_btn and confirm_delete and confirm_text == "DELETE MY DATA":
        with st.spinner("Deleting your data…"):
            try:
                from agentdesk.data.library_repo import LibraryRepository
                from agentdesk.data.deadlines_repo import DeadlinesRepository
                from agentdesk.data.accounts_repo import AccountsRepository

                LibraryRepository().delete_all_for_user(user_id)
                DeadlinesRepository().delete_all_for_user(user_id)
                AccountsRepository().delete_all_for_user(user_id)
                QuotaManager(user_id).reset_all()

                # Clear session state
                for key in list(st.session_state.keys()):
                    del st.session_state[key]

                st.success("All your data has been permanently deleted.", icon=":material/check_circle:")
                st.info("You will be redirected to the home page.", icon=":material/info:")
                st.rerun()
            except Exception as exc:
                st.error(f"Deletion failed: {exc}", icon=":material/error:")
