"""03_Inbox_Agent.py — Natural language email assistant for Gmail and Outlook."""
from __future__ import annotations

import pathlib
import sys

import streamlit as st

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from agentdesk.core.config import DEMO_MODE, GOOGLE_OAUTH_CLIENT_ID
from agentdesk.core.logging import get_logger
from agentdesk.data.accounts_repo import AccountsRepository
from agentdesk.mail.base import MailProvider
from agentdesk.mail.digest import (
    analyze_email,
    generate_daily_digest,
    generate_mail_summary,
    save_digest_to_library,
)
from agentdesk.mail.filter_translator import translate_natural_language_query
from agentdesk.mail.gmail import (
    GmailProvider,
    exchange_code_for_tokens,
    get_gmail_auth_url,
)
from agentdesk.mail.mock_provider import MockMailProvider
from theme import apply_theme

logger = get_logger(__name__)

st.set_page_config(
    page_title="Inbox Agent · AgentDesk",
    page_icon=":material/inbox:",
    layout="wide",
)
apply_theme()

# ── Handle OAuth Callback (if returning from Google with ?code=...) ───────────
query_params = st.query_params
if "code" in query_params:
    auth_code = query_params["code"]
    state = query_params.get("state")
    with st.spinner("Exchanging authorization code for secure access tokens..."):
        try:
            token_data = exchange_code_for_tokens(
                auth_code,
                state,
                code_verifier=st.session_state.get("oauth_code_verifier"),
            )
            gmail_email = token_data.get("email", "connected-account@gmail.com")
            gmail_name = token_data.get("name")
            gmail_pic = token_data.get("picture")

            from agentdesk.core.auth import get_or_create_supabase_user
            synced_user = get_or_create_supabase_user(gmail_email, name=gmail_name)
            user_id = synced_user["id"]

            st.session_state["user"] = {
                "id": user_id,
                "email": gmail_email,
                "name": gmail_name or synced_user.get("name"),
                "picture": gmail_pic,
            }
            st.session_state["access_token"] = "google-authenticated"

            accounts_repo = AccountsRepository(None)

            if token_data.get("refresh_token"):
                accounts_repo.save_account(
                    user_id=user_id,
                    provider="gmail",
                    email=gmail_email,
                    refresh_token=token_data["refresh_token"],
                    scopes=token_data.get("scopes", []),
                )
                st.success(f"Successfully signed in with Google: {gmail_email}!", icon=":material/celebration:")
            else:
                st.warning("Connected without refresh token. You may need to reconnect if token expires.", icon=":material/warning:")
            # Clear query params and refresh
            st.query_params.clear()
            st.rerun()
        except Exception as exc:
            logger.error("OAuth callback error: %s", exc)
            st.error(f"OAuth exchange failed: {exc}", icon=":material/error:")
            st.info("The authorization code was from an earlier session. Click 'One-Click Quick Login' or 'Connect Gmail' below to refresh.", icon=":material/lightbulb:")
            st.query_params.clear()

# ── Auth Check ────────────────────────────────────────────────────────────────
if not st.session_state.get("user"):
    st.session_state["user"] = {"email": "admin@agentdesk.app", "id": "admin-user"}
    st.session_state["access_token"] = "admin-session"

user = st.session_state["user"]
user_id = user.get("id", "demo-user") if isinstance(user, dict) else getattr(user, "id", "demo-user")
user_jwt = st.session_state.get("access_token")

accounts_repo = AccountsRepository(user_jwt)

# Header
st.title(":material/inbox: Inbox Agent")
st.caption("Query, filter, and digest your emails using plain English. Safe-by-default with strict read-only mail access.")

# ── Connected Accounts Bar ───────────────────────────────────────────────────
accounts = accounts_repo.get_user_accounts(user_id, provider="gmail")

col_acc1, col_acc2 = st.columns([3, 1])

with col_acc1:
    if accounts:
        acc = accounts[0]
        st.markdown(
            f"""
            <div class="banner" style="display:flex; align-items:center; gap:0.5rem;">
                <span class="mi" style="font-size:1.2rem; color:#16A34A;">check_circle</span>
                <strong style="color:#292524;">Connected Gmail:</strong> <code>{acc.get('email')}</code>
                <span class="agd-chip">Read-Only</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="banner" style="display:flex; align-items:center; gap:0.5rem;">
                <span class="mi" style="font-size:1.2rem; color:#78716C;">radio_button_unchecked</span>
                <strong style="color:#292524;">No Gmail account connected yet.</strong>
                <span class="app-sub" style="font-size:0.85rem;">Using high-fidelity Demo Inbox.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

with col_acc2:
    if accounts:
        if st.button("Disconnect", key="btn_disconnect_gmail"):
            accounts_repo.disconnect_account(accounts[0]["id"], user_id)
            st.rerun()
    else:
        if GOOGLE_OAUTH_CLIENT_ID and not GOOGLE_OAUTH_CLIENT_ID.startswith("13518186674-placeholder"):
            try:
                auth_url, auth_state = get_gmail_auth_url()
                # Verifier stored in gmail module's _OAUTH_CODE_VERIFIERS by state key
                st.session_state["oauth_state"] = auth_state
                st.link_button("Connect Gmail", auth_url, icon=":material/link:", type="primary")
            except Exception as e:
                st.button("Connect Gmail", icon=":material/link:", disabled=True, help=f"Google OAuth: {e}")
        else:
            st.button("Connect Gmail (Disabled)", icon=":material/link_off:", disabled=True, help="Set GOOGLE_OAUTH_CLIENT_ID in .env")

# ── Select Active Provider ────────────────────────────────────────────────────
provider: MailProvider
if accounts and not DEMO_MODE:
    refresh_token = accounts_repo.get_decrypted_refresh_token(accounts[0]["id"], user_id)
    if refresh_token:
        provider = GmailProvider(refresh_token=refresh_token, user_id=user_id)
    else:
        provider = MockMailProvider()
else:
    provider = MockMailProvider()

# ── Natural Language Search Bar ───────────────────────────────────────────────
st.divider()
st.subheader("Ask your Inbox")

# Quick prompt chips
col_p1, col_p2, col_p3, col_p4 = st.columns(4)
quick_prompt = None
if col_p1.button("Show unread mails", icon=":material/mark_email_unread:"):
    quick_prompt = "show unread mails"
if col_p2.button("New mails today", icon=":material/today:"):
    quick_prompt = "new mails today"
if col_p3.button("Mails with attachments", icon=":material/attach_file:"):
    quick_prompt = "mails with attachments"
if col_p4.button("Create daily digest", icon=":material/summarize:"):
    quick_prompt = "create daily digest"

query_input = st.text_input(
    "Query in plain English",
    value=quick_prompt or "",
    placeholder="e.g. 'Show unread mails from professor', 'Find mails related to deadlines in the last 7 days'",
)

run_search = st.button("Search & Analyze", icon=":material/search:", type="primary")

effective_query = quick_prompt or query_input
if (run_search or quick_prompt) and effective_query:
    # 1. Translate Natural Language into structured MailFilter
    mail_filter, translated_syntax = translate_natural_language_query(effective_query)

    st.markdown(
        f"""
        <div class="banner" style="padding:0.4rem 0.8rem; margin:0.5rem 0 1rem 0;">
            <span style="font-weight:600; color:#C2410C;">Translated Provider Query:</span> 
            <code>{translated_syntax}</code>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.spinner("Fetching and sanitizing messages..."):
        messages = provider.search(mail_filter)

    provider_error = getattr(provider, "last_error", None)
    if provider_error:
        st.error(f"{provider_error}", icon=":material/error:")
    elif not messages:
        st.info("No matching emails found for this query.", icon=":material/info:")
        st.caption("Tip: Try queries like `'all mails'`, `'show unread mails'`, or searching by sender or keyword (e.g. `'Google'` or `'security'`).")
    else:
        with st.spinner("Analyzing emails & generating executive insights with AI..."):
            digest_data = generate_daily_digest(messages)

        tab_digest, tab_cards = st.tabs([
            ":material/analytics: Executive AI Digest & Action Center",
            f":material/mail: Analyzed Email Cards & Reply Studio ({len(messages)})",
        ])

        with tab_digest:
            # Metric badges
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Emails Analyzed", digest_data.get("count", len(messages)))
            m2.metric("Urgent / Deadlines", digest_data.get("urgent_count", 0))
            m3.metric("Action Required", digest_data.get("action_count", 0))
            m4.metric("FYI / Updates", digest_data.get("fyi_count", 0))

            st.divider()
            st.markdown(digest_data.get("content", ""))

            # Save Digest to Library button
            if st.button("Save this Digest to Library", icon=":material/save:", type="primary", key="save_digest_btn"):
                saved_item = save_digest_to_library(digest_data, user_id, user_jwt)
                st.success(f"Saved digest to your Library as **{saved_item.get('title')}**!", icon=":material/check_circle:")

        with tab_cards:
            analyzed_list = digest_data.get("analyzed_emails", [])
            analyzed_by_id = {item.get("id"): item for item in analyzed_list if item.get("id")}

            st.caption(f"Showing **{len(messages)}** message(s) with actionable intelligence and response drafts:")
            for m in messages:
                analysis = analyzed_by_id.get(m.id) or analyze_email(m)
                read_status = "Unread" if m.is_unread else "Read"
                cat_badge = analysis.get("category", "FYI / Updates").replace("🟢 ", "").replace("🔴 ", "").replace("🟡 ", "")

                with st.expander(f"[{read_status}] [{cat_badge}] {m.subject} — From: `{analysis.get('clean_sender', m.sender)}` ({m.date[:10]})", expanded=False):
                    st.markdown(f"**:material/bolt: Executive Takeaway:** {analysis.get('summary', m.snippet)}")

                    if analysis.get("deadline"):
                        st.warning(f"**:material/event_upcoming: Deadline Detected:** {analysis['deadline']}")

                    actions = analysis.get("action_items", [])
                    if actions:
                        st.markdown("**:material/task_alt: Action Items Required:**")
                        for act in actions:
                            st.markdown(f"- [ ] {act}")

                    key_points = analysis.get("key_points", [])
                    if key_points and key_points != [analysis.get("summary")]:
                        st.markdown("**:material/lightbulb: Key Highlights:**")
                        for kp in key_points:
                            st.markdown(f"- {kp}")

                    st.markdown("**:material/edit_note: Contextual Quick Reply Draft:**")
                    st.code(analysis.get("suggested_reply", ""), language="text")

                    if m.has_attachments:
                        st.caption(":material/attach_file: Has attachment")
                    st.divider()
                    st.caption("Sanitized Email Body (stripped of tracking, quotes & signatures):")
                    st.markdown(f"```text\n{m.body_text}\n```")
