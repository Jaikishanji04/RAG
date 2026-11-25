"""app.py — AgentDesk landing page with login / sign-up."""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="AgentDesk",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

from agentdesk.ui.theme import inject_theme, chip
from agentdesk.core.config import DEMO_MODE, SUPABASE_URL, SUPABASE_ANON_KEY

inject_theme()

# ── Demo-mode banner ────────────────────────────────────────────────────────
if DEMO_MODE:
    st.info("🧪 **Demo Mode** – No real API calls are made. Showing sample data.")

# ── Session state defaults ───────────────────────────────────────────────────
if "user" not in st.session_state:
    st.session_state["user"] = None
if "access_token" not in st.session_state:
    st.session_state["access_token"] = None


def _login_ui() -> None:
    st.markdown("## 👋 Welcome to AgentDesk")
    st.markdown("Your AI-powered study assistant and inbox agent.")

    # 1-Click Instant Demo Login
    st.info("💡 **Quick Test:** Click the button below to jump straight in, or log in with a Supabase account.", icon="⚡")
    if st.button("🚀 One-Click Instant Login (Guest / Demo)", type="primary", use_container_width=True, key="btn_quick_demo"):
        st.session_state["user"] = {"email": "demo@agentdesk.app", "id": "demo-user"}
        st.session_state["access_token"] = "demo-token"
        st.rerun()

    st.markdown("<div style='text-align: center; margin: 0.8rem 0; color: #888;'>— OR LOG IN WITH SUPABASE ACCOUNT —</div>", unsafe_allow_html=True)

    tab_login, tab_signup = st.tabs(["Log in", "Sign up"])

    with tab_login:
        email = st.text_input("Email", value="admin@agentdesk.app", key="login_email")
        password = st.text_input("Password", value="Password@123", type="password", key="login_password")
        if st.button("Log in with Supabase", key="btn_login", use_container_width=True):
            if not email or not password:
                st.warning("Please enter both email and password, or use the One-Click Instant Login above.")
                return
            if DEMO_MODE:
                st.session_state["user"] = {"email": email, "id": "demo-user"}
                st.session_state["access_token"] = "demo-token"
                st.rerun()
            else:
                if not SUPABASE_URL or not SUPABASE_ANON_KEY:
                    st.error("⚠️ SUPABASE_URL or SUPABASE_ANON_KEY not set. Check your .env file.")
                    return
                try:
                    from supabase import create_client
                    sb = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
                    res = sb.auth.sign_in_with_password({"email": email, "password": password})
                    st.session_state["user"] = res.user
                    st.session_state["access_token"] = res.session.access_token
                    st.rerun()
                except Exception as e:
                    st.error(f"Login failed: {e}")
                    st.caption("Tip: You can use the **One-Click Instant Login** button above to bypass Supabase.")

    with tab_signup:
        email2 = st.text_input("Email", key="signup_email")
        password2 = st.text_input("Password (min 6 chars)", type="password", key="signup_password")
        if st.button("Create account", key="btn_signup"):
            if DEMO_MODE:
                st.success("Demo mode: sign-up simulated. Click Log in with any credentials.")
                return
            if not SUPABASE_URL or not SUPABASE_ANON_KEY:
                st.error("⚠️ SUPABASE_URL or SUPABASE_ANON_KEY not set.")
                return
            try:
                from supabase import create_client
                sb = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
                sb.auth.sign_up({"email": email2, "password": password2})
                st.success("✅ Account created! Check your email to confirm, then log in.")
            except Exception as e:
                st.error(f"Sign-up failed: {e}")


def _hero() -> None:
    st.markdown(
        """
        <div style='text-align:center; padding: 2rem 0 1rem 0'>
          <h1 style='font-size:2.8rem; color:#0D7377'>🤖 AgentDesk</h1>
          <p style='font-size:1.2rem; color:#6B7280'>
            Study smarter · Manage your inbox · Never miss a deadline
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cols = st.columns(4)
    features = [
        ("📚", "Study Workspace", "Upload lectures, PDFs, slides. Get summaries, flashcards and quizzes."),
        ("🗂️", "Personal Library", "Every summary saved. Search, filter, export and revisit anytime."),
        ("📬", "Inbox Agent", "Query your Gmail in plain English. Digest, summarise and prioritise mail."),
        ("🔒", "Private by Design", "Per-user data isolation. Read-only mail access. You own your data."),
    ]
    for col, (icon, title, desc) in zip(cols, features):
        col.markdown(
            f"""<div class="agd-card" style="text-align:center">
                <div style="font-size:2rem">{icon}</div>
                <strong>{title}</strong>
                <p class="agd-muted">{desc}</p>
            </div>""",
            unsafe_allow_html=True,
        )


# ── Main routing ─────────────────────────────────────────────────────────────
if st.session_state["user"]:
    user = st.session_state["user"]
    email_display = user.get("email", "User") if isinstance(user, dict) else getattr(user, "email", "User")
    with st.sidebar:
        st.markdown(f"**👤 {email_display}**")
        if st.button("Log out"):
            st.session_state.clear()
            st.rerun()
    st.success(f"✅ Logged in as **{email_display}**. Use the sidebar to navigate.")
    _hero()
else:
    _hero()
    st.divider()
    _login_ui()
