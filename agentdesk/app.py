"""app.py — AgentDesk landing page with proper Login / Sign-up UI."""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="AgentDesk",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

from agentdesk.ui.theme import inject_theme
from agentdesk.core.config import DEMO_MODE, SUPABASE_URL, SUPABASE_ANON_KEY

inject_theme()

# ── Custom CSS for auth card ─────────────────────────────────────────────────
st.markdown("""
<style>
.auth-card {
    background: #1a1a2e;
    border: 1px solid #2d2d4a;
    border-radius: 16px;
    padding: 2.5rem 2rem;
    max-width: 460px;
    margin: 0 auto;
}
.auth-title {
    font-size: 1.8rem;
    font-weight: 700;
    color: #0D7377;
    margin-bottom: 0.25rem;
    text-align: center;
}
.auth-subtitle {
    color: #6B7280;
    text-align: center;
    margin-bottom: 1.5rem;
    font-size: 0.95rem;
}
.divider-text {
    text-align: center;
    color: #6B7280;
    font-size: 0.85rem;
    margin: 0.8rem 0;
}
.feature-pill {
    display: inline-block;
    background: #0D737720;
    color: #0D7377;
    border-radius: 20px;
    padding: 0.2rem 0.75rem;
    font-size: 0.8rem;
    margin: 0.2rem;
    border: 1px solid #0D737740;
}
</style>
""", unsafe_allow_html=True)

# ── Session state defaults ───────────────────────────────────────────────────
if "user" not in st.session_state:
    st.session_state["user"] = None
if "access_token" not in st.session_state:
    st.session_state["access_token"] = None
if "auth_error" not in st.session_state:
    st.session_state["auth_error"] = None

# ── Handle OAuth Callback if returning from Google ───────────────────────────
query_params = st.query_params
if "code" in query_params:
    auth_code = query_params["code"]
    state = query_params.get("state")
    with st.spinner("Signing in with Google..."):
        try:
            from agentdesk.mail.gmail import exchange_code_for_tokens
            from agentdesk.core.auth import get_or_create_supabase_user
            from agentdesk.data.accounts_repo import AccountsRepository

            token_data = exchange_code_for_tokens(
                auth_code,
                state,
                code_verifier=st.session_state.get("oauth_code_verifier"),
            )
            gmail_email = token_data.get("email", "")
            gmail_name = token_data.get("name")
            gmail_pic = token_data.get("picture")

            synced_user = get_or_create_supabase_user(gmail_email, name=gmail_name)
            user_id = synced_user["id"]

            st.session_state["user"] = {
                "id": user_id,
                "email": gmail_email,
                "name": gmail_name or synced_user.get("name"),
                "picture": gmail_pic,
            }
            st.session_state["access_token"] = "google-authenticated"

            if token_data.get("refresh_token"):
                AccountsRepository(None).save_account(
                    user_id=user_id,
                    provider="gmail",
                    email=gmail_email,
                    refresh_token=token_data["refresh_token"],
                    scopes=token_data.get("scopes", []),
                )
            st.query_params.clear()
            st.rerun()
        except Exception as exc:
            st.session_state["auth_error"] = f"Google Sign-In failed: {exc}"
            st.query_params.clear()


# ── Supabase Auth helper ─────────────────────────────────────────────────────
def _get_supabase():
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return None
    try:
        from supabase import create_client
        return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    except Exception:
        return None


def _do_login(email: str, password: str) -> bool:
    if DEMO_MODE:
        st.session_state["user"] = {"email": email, "id": "demo-user"}
        st.session_state["access_token"] = "demo-token"
        return True
    sb = _get_supabase()
    if not sb:
        st.session_state["auth_error"] = "Supabase not configured."
        return False
    try:
        res = sb.auth.sign_in_with_password({"email": email, "password": password})
        user = res.user
        st.session_state["user"] = {
            "id": str(user.id),
            "email": user.email,
        }
        st.session_state["access_token"] = res.session.access_token
        st.session_state["auth_error"] = None
        return True
    except Exception as exc:
        msg = str(exc)
        if "Invalid login credentials" in msg:
            st.session_state["auth_error"] = "❌ Wrong email or password."
        elif "Email not confirmed" in msg:
            st.session_state["auth_error"] = "📧 Please verify your email first — check your inbox."
        else:
            st.session_state["auth_error"] = f"Login failed: {exc}"
        return False


def _do_signup(email: str, password: str, confirm: str) -> bool:
    if DEMO_MODE:
        st.session_state["auth_error"] = "Demo mode: Sign-up is simulated. Use the Guest login instead."
        return False
    if password != confirm:
        st.session_state["auth_error"] = "❌ Passwords do not match."
        return False
    if len(password) < 6:
        st.session_state["auth_error"] = "❌ Password must be at least 6 characters."
        return False
    sb = _get_supabase()
    if not sb:
        st.session_state["auth_error"] = "Supabase not configured."
        return False
    try:
        sb.auth.sign_up({"email": email, "password": password})
        st.session_state["auth_error"] = None
        return True
    except Exception as exc:
        st.session_state["auth_error"] = f"Sign-up failed: {exc}"
        return False


# ── Hero section ─────────────────────────────────────────────────────────────
def _hero():
    st.markdown("""
    <div style='text-align:center; padding: 1.5rem 0 1rem 0'>
      <h1 style='font-size:2.8rem; color:#0D7377; margin-bottom:0.3rem'>🤖 AgentDesk</h1>
      <p style='font-size:1.15rem; color:#6B7280'>
        Study smarter · Manage your inbox · Never miss a deadline
      </p>
      <div style='margin-top:0.75rem'>
        <span class="feature-pill">📚 Study Workspace</span>
        <span class="feature-pill">📬 Inbox Agent</span>
        <span class="feature-pill">📅 Deadlines</span>
        <span class="feature-pill">🤖 AI Assistant</span>
        <span class="feature-pill">🗂️ Library</span>
      </div>
    </div>
    """, unsafe_allow_html=True)


# ── Auth UI ───────────────────────────────────────────────────────────────────
def _auth_ui():
    col_l, col_m, col_r = st.columns([1, 1.6, 1])
    with col_m:
        st.markdown('<div class="auth-card">', unsafe_allow_html=True)
        st.markdown('<div class="auth-title">Welcome Back 👋</div>', unsafe_allow_html=True)
        st.markdown('<div class="auth-subtitle">Sign in to your AgentDesk account</div>', unsafe_allow_html=True)

        # Error display
        if st.session_state.get("auth_error"):
            st.error(st.session_state["auth_error"])

        # ── 1-Click Sign in with Google ──────────────────────────────────────
        from agentdesk.core.config import GOOGLE_OAUTH_CLIENT_ID
        from agentdesk.mail.gmail import get_gmail_auth_url
        if GOOGLE_OAUTH_CLIENT_ID and not GOOGLE_OAUTH_CLIENT_ID.startswith("13518186674-placeholder"):
            try:
                auth_url, auth_state = get_gmail_auth_url()
                st.session_state["oauth_state"] = auth_state
                st.link_button("🌐 Continue with Google", auth_url, use_container_width=True, type="primary")
            except Exception as e:
                st.button("🌐 Continue with Google", disabled=True, help=f"Google OAuth: {e}")

        # Guest login button
        if DEMO_MODE:
            st.info("🧪 Demo Mode — using simulated data, no real API calls.")

        if st.button("🚀 Continue as Guest (Demo)", use_container_width=True, type="secondary"):
            st.session_state["user"] = {"email": "guest@agentdesk.app", "id": "demo-user"}
            st.session_state["access_token"] = "demo-token"
            st.session_state["auth_error"] = None
            st.rerun()

        st.markdown('<div class="divider-text">— or use email & password —</div>', unsafe_allow_html=True)

        tab_login, tab_signup = st.tabs(["🔑 Log in", "✨ Sign up"])

        with tab_login:
            with st.form("login_form", clear_on_submit=False):
                email = st.text_input("Email address", placeholder="you@example.com", key="li_email")
                password = st.text_input("Password", type="password", placeholder="••••••••", key="li_pw")

                col_btn, col_link = st.columns([2, 1])
                submitted = col_btn.form_submit_button("Log in →", type="primary", use_container_width=True)
                if submitted:
                    if not email or not password:
                        st.session_state["auth_error"] = "Please fill in both fields."
                        st.rerun()
                    elif _do_login(email, password):
                        st.rerun()
                    else:
                        st.rerun()

        with tab_signup:
            with st.form("signup_form", clear_on_submit=False):
                email2 = st.text_input("Email address", placeholder="you@example.com", key="su_email")
                password2 = st.text_input("Password (min 6 chars)", type="password", placeholder="••••••••", key="su_pw")
                confirm2 = st.text_input("Confirm password", type="password", placeholder="••••••••", key="su_pw2")
                submitted2 = st.form_submit_button("Create account →", type="primary", use_container_width=True)
                if submitted2:
                    if _do_signup(email2, password2, confirm2):
                        st.success("✅ Account created! Check your email for a confirmation link, then log in.")
                    else:
                        st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)


# ── Logged-in sidebar ────────────────────────────────────────────────────────
def _logged_in_sidebar():
    user = st.session_state["user"]
    email_display = (
        user.get("email", "User") if isinstance(user, dict)
        else getattr(user, "email", "User")
    )
    name_display = (
        user.get("name", "") if isinstance(user, dict)
        else getattr(user, "name", "")
    )
    pic_display = (
        user.get("picture") if isinstance(user, dict)
        else getattr(user, "picture", None)
    )
    is_guest = "demo-user" in str(
        user.get("id", "") if isinstance(user, dict) else getattr(user, "id", "")
    )

    with st.sidebar:
        if pic_display:
            st.image(pic_display, width=54)
        if name_display:
            st.markdown(f"**{name_display}**")
        st.markdown(f"`{email_display}`")
        if is_guest:
            st.caption("🎭 Guest mode — data is session-only")
        else:
            st.caption("🔐 Signed in with Supabase")
        if st.button("Log out", use_container_width=True):
            # Try to sign out from Supabase
            if not DEMO_MODE and not is_guest:
                try:
                    sb = _get_supabase()
                    if sb:
                        sb.auth.sign_out()
                except Exception:
                    pass
            st.session_state.clear()
            st.rerun()


# ── Main routing ─────────────────────────────────────────────────────────────
if st.session_state["user"]:
    _logged_in_sidebar()
    user = st.session_state["user"]
    email_display = (
        user.get("email", "User") if isinstance(user, dict)
        else getattr(user, "email", "User")
    )
    is_guest = "demo-user" in str(
        user.get("id", "") if isinstance(user, dict) else getattr(user, "id", "")
    )

    _hero()
    st.divider()

    if is_guest:
        st.info("👋 You're browsing as a **Guest**. All features work with demo data. [Create a free account](#) to save your work permanently.", icon="💡")
    else:
        st.success(f"✅ Signed in as **{email_display}**. Your data is saved to Supabase.", icon="🔐")

    # Feature cards
    cols = st.columns(4)
    cards = [
        ("📚", "Study Workspace", "Upload lectures, PDFs & slides. Get AI summaries, flashcards and quizzes.", "Study_Workspace"),
        ("🗂️", "Library", "Every summary saved. Search, filter and revisit anytime.", "Library"),
        ("📬", "Inbox Agent", "Query Gmail in plain English. Digest, summarise and prioritise.", "Inbox_Agent"),
        ("🤖", "AI Assistant", "Ask anything about your documents, emails and deadlines.", "Agent"),
    ]
    for col, (icon, title, desc, page) in zip(cols, cards):
        col.markdown(
            f"""<div class="agd-card" style="text-align:center; cursor:pointer">
                <div style="font-size:2rem">{icon}</div>
                <strong>{title}</strong>
                <p class="agd-muted" style="font-size:0.85rem">{desc}</p>
            </div>""",
            unsafe_allow_html=True,
        )
else:
    _hero()
    st.divider()
    _auth_ui()
