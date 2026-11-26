"""04_Deadlines.py — Deadline and Task Extraction with Google Calendar Synchronization."""
from __future__ import annotations

import pathlib
import sys

import streamlit as st

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from agentdesk.calendar_sync.extractor import scan_and_extract_deadlines
from agentdesk.calendar_sync.google_calendar import GoogleCalendarSync
from agentdesk.core.config import DEMO_MODE
from agentdesk.core.logging import get_logger
from agentdesk.data.accounts_repo import AccountsRepository
from agentdesk.data.deadlines_repo import DeadlinesRepository
from agentdesk.jobs.reminders import check_approaching_deadlines
from agentdesk.mail.base import MailFilter
from agentdesk.mail.gmail import GmailProvider
from agentdesk.mail.mock_provider import MockMailProvider
from theme import apply_theme

logger = get_logger(__name__)

st.set_page_config(
    page_title="Deadlines & Calendar Sync · AgentDesk",
    page_icon=":material/event_upcoming:",
    layout="wide",
)
apply_theme()

# ── Authentication Check ──────────────────────────────────────────────────────
if not st.session_state.get("user"):
    st.warning("Please log in to view your deadlines.", icon=":material/warning:")
    if st.button("One-Click Quick Login", icon=":material/rocket_launch:", type="primary"):
        st.session_state["user"] = {"email": "admin@agentdesk.app", "id": "admin-user"}
        st.session_state["access_token"] = "admin-session"
        st.rerun()
    st.stop()

user = st.session_state["user"]
user_id = user.get("id", "demo-user") if isinstance(user, dict) else getattr(user, "id", "demo-user")
user_jwt = st.session_state.get("access_token")

deadlines_repo = DeadlinesRepository(user_jwt)
accounts_repo = AccountsRepository(user_jwt)

# Header
st.title(":material/event_upcoming: Deadlines & Task Extraction")
st.caption("AI-extracted deadlines from your emails. Safe by default: write actions to Google Calendar require explicit human confirmation.")

# ── Approaching Deadlines Banner ──────────────────────────────────────────────
approaching = check_approaching_deadlines(user_id, offset_hours=48)
if approaching:
    with st.container():
        st.markdown(
            f"""
            <div class="banner" style="border-left:4px solid #DC2626;">
                <strong style="color:#DC2626;"><span class="mi" style="font-size:18px; vertical-align:middle; margin-right:4px;">notifications_active</span>Approaching Deadlines Alert:</strong> You have <b>{len(approaching)}</b> confirmed deadline(s) due within 48 hours!
            </div>
            """,
            unsafe_allow_html=True,
        )

# ── Scan Inbox for Deadlines ──────────────────────────────────────────────────
top_col1, top_col2 = st.columns([3, 1])

with top_col1:
    st.subheader("Extract Deadlines from Emails")
    st.caption("Scan recent emails for homework assignments, exams, project submissions, meetings, or bills.")

with top_col2:
    scan_btn = st.button("Scan Recent Emails", icon=":material/search:", type="primary", use_container_width=True)

if scan_btn:
    with st.spinner("Scanning inbox and extracting deadlines with Qwen2.5..."):
        # Select provider
        accounts = accounts_repo.get_user_accounts(user_id, provider="gmail")
        if accounts and not DEMO_MODE:
            token = accounts_repo.get_decrypted_refresh_token(accounts[0]["id"], user_id)
            provider = GmailProvider(token, user_id) if token else MockMailProvider()
        else:
            provider = MockMailProvider()

        # Fetch recent messages
        messages = provider.search(MailFilter(max_results=8))
        extracted = scan_and_extract_deadlines(messages)

        new_count = 0
        for item in extracted:
            _, is_new = deadlines_repo.save_deadline(user_id, item)
            if is_new:
                new_count += 1

        if new_count > 0:
            st.success(f"Discovered **{new_count}** new pending deadline(s)!", icon=":material/celebration:")
        else:
            st.info("No new deadlines discovered (all were already recorded or deduplicated).", icon=":material/info:")
        st.rerun()

# ── Deadlines Management Tabs ─────────────────────────────────────────────────
st.divider()

tab_pending, tab_confirmed, tab_dismissed = st.tabs([
    ":material/hourglass_top: Pending Confirmation",
    ":material/event_available: Confirmed & Calendar Synced",
    ":material/archive: Dismissed",
])

# Helper for priority color tag
def _priority_badge(priority: str) -> str:
    p = priority.lower()
    if p == "high":
        return '<span style="background:rgba(220,38,38,0.12); color:#DC2626; padding:0.15rem 0.6rem; border-radius:999px; font-weight:600; font-size:0.75rem;"><span class="mi" style="font-size:12px; vertical-align:middle; margin-right:2px;">error</span>HIGH</span>'
    elif p == "medium":
        return '<span style="background:rgba(217,119,6,0.12); color:#D97706; padding:0.15rem 0.6rem; border-radius:999px; font-weight:600; font-size:0.75rem;"><span class="mi" style="font-size:12px; vertical-align:middle; margin-right:2px;">warning</span>MEDIUM</span>'
    return '<span style="background:rgba(22,163,74,0.12); color:#16A34A; padding:0.15rem 0.6rem; border-radius:999px; font-weight:600; font-size:0.75rem;"><span class="mi" style="font-size:12px; vertical-align:middle; margin-right:2px;">check_circle</span>LOW</span>'

# Tab 1: Pending Deadlines
with tab_pending:
    pending_items = deadlines_repo.get_user_deadlines(user_id, status="pending")

    if not pending_items:
        st.markdown(
            """
            <div style="text-align:center; padding:2rem 1rem;">
                <div class="icon-chip" style="margin:0 auto 1rem auto; width:56px; height:56px; border-radius:14px;"><span class="mi" style="font-size:32px;">event_available</span></div>
                <h4>No pending deadlines to review!</h4>
                <p class="agd-muted">Click <b>Scan Recent Emails</b> above to detect upcoming deadlines from your inbox.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.caption(f"Review and confirm **{len(pending_items)}** detected deadline(s):")
        for d in pending_items:
            with st.container():
                st.markdown(
                    f"""
                    <div class="card" style="margin-bottom:0.8rem; border-left: 4px solid #C2410C;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <h4 style="margin:0; font-size:1.1rem; color:#292524;">{d['title']}</h4>
                            <div>{_priority_badge(d['priority'])} <span class="agd-chip">{d['type'].title()}</span></div>
                        </div>
                        <div style="color:#C2410C; font-weight:600; margin:0.3rem 0;">
                            <span class="mi" style="font-size:16px; vertical-align:middle;">schedule</span> Due: {d['due_datetime'].replace('T', ' ')} ({d.get('timezone', 'UTC')})
                        </div>
                        <div style="font-size:0.85rem; color:#78716C; background:#FAF7F2; padding:0.4rem 0.8rem; border-radius:6px; margin-top:0.3rem; border:1px solid #EAE2D6;">
                            <span class="mi" style="font-size:16px; vertical-align:middle;">format_quote</span> <i>"{d.get('source_snippet', '')}"</i>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                b_col1, b_col2, b_col3 = st.columns([2, 1, 3])
                with b_col1:
                    if st.button("Confirm & Add to Calendar", icon=":material/event_available:", key=f"conf_{d['id']}", type="primary"):
                        with st.spinner("Syncing event to Google Calendar..."):
                            # Get refresh token if available
                            accounts = accounts_repo.get_user_accounts(user_id, provider="gmail")
                            token = accounts_repo.get_decrypted_refresh_token(accounts[0]["id"], user_id) if accounts else None
                            gcal = GoogleCalendarSync(refresh_token=token)
                            event_id = gcal.create_calendar_event(d)
                            deadlines_repo.confirm_deadline(d["id"], user_id, calendar_event_id=event_id)
                        st.success(f"Added '{d['title']}' to Google Calendar!", icon=":material/check_circle:")
                        st.rerun()

                with b_col2:
                    if st.button("Dismiss", icon=":material/close:", key=f"dism_{d['id']}"):
                        deadlines_repo.dismiss_deadline(d["id"], user_id)
                        st.rerun()

# Tab 2: Confirmed & Calendar Synced
with tab_confirmed:
    confirmed_items = deadlines_repo.get_user_deadlines(user_id, status="confirmed")

    if not confirmed_items:
        st.info("No confirmed calendar events yet.", icon=":material/info:")
    else:
        st.caption(f"Currently tracking **{len(confirmed_items)}** confirmed calendar deadline(s):")
        for d in confirmed_items:
            with st.container():
                evt_id = d.get("calendar_event_id") or "simulated_id"
                st.markdown(
                    f"""
                    <div class="card" style="margin-bottom:0.8rem; border-left: 4px solid #C2410C;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <h4 style="margin:0; font-size:1.05rem; color:#292524;">{d['title']}</h4>
                            <span style="background:rgba(22,163,74,0.12); color:#16A34A; padding:0.15rem 0.6rem; border-radius:999px; font-weight:600; font-size:0.75rem;"><span class="mi" style="font-size:14px; vertical-align:middle;">event_available</span> Synced to Google Calendar</span>
                        </div>
                        <div class="app-sub" style="font-size:0.85rem; margin:0.2rem 0;">
                            Due: {d['due_datetime'].replace('T', ' ')} · Event ID: <code>{evt_id}</code>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button("Undo / Remove from Calendar", icon=":material/undo:", key=f"undo_{d['id']}"):
                    accounts = accounts_repo.get_user_accounts(user_id, provider="gmail")
                    token = accounts_repo.get_decrypted_refresh_token(accounts[0]["id"], user_id) if accounts else None
                    gcal = GoogleCalendarSync(refresh_token=token)
                    if d.get("calendar_event_id"):
                        gcal.delete_calendar_event(d["calendar_event_id"])
                    deadlines_repo.undo_confirmation(d["id"], user_id)
                    st.success("Reverted deadline to Pending.", icon=":material/check_circle:")
                    st.rerun()

# Tab 3: Dismissed
with tab_dismissed:
    dismissed_items = deadlines_repo.get_user_deadlines(user_id, status="dismissed")

    if not dismissed_items:
        st.caption("No dismissed deadlines.")
    else:
        for d in dismissed_items:
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{d['title']}** — Due: `{d['due_datetime'][:10]}`")
            if c2.button("Restore", icon=":material/restore:", key=f"rst_{d['id']}"):
                deadlines_repo.undo_confirmation(d["id"], user_id)
                st.rerun()
