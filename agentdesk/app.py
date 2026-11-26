"""app.py — AgentDesk landing page with proper Login / Sign-up UI."""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="AgentDesk",
    page_icon=":material/smart_toy:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from theme import apply_theme

apply_theme()

from agentdesk.core.config import DEMO_MODE, SUPABASE_URL, SUPABASE_ANON_KEY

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
            st.session_state["auth_error"] = "Wrong email or password."
        elif "Email not confirmed" in msg:
            st.session_state["auth_error"] = "Please verify your email first — check your inbox."
        else:
            st.session_state["auth_error"] = f"Login failed: {exc}"
        return False


def _do_signup(email: str, password: str, confirm: str) -> bool:
    if DEMO_MODE:
        st.session_state["auth_error"] = "Demo mode: Sign-up is simulated. Use the Guest login instead."
        return False
    if password != confirm:
        st.session_state["auth_error"] = "Passwords do not match."
        return False
    if len(password) < 6:
        st.session_state["auth_error"] = "Password must be at least 6 characters."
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
      <h1 class="app-title"><span class="mi" style="font-size:2.4rem; color:var(--primary); vertical-align:middle; margin-right:8px;">smart_toy</span>AgentDesk</h1>
      <p class="app-sub">
        Study smarter · Manage your inbox · Never miss a deadline
      </p>
      <div style='margin-top:0.75rem'>
        <span class="feature-pill"><span class="mi" style="font-size:16px; margin-right:4px;">auto_stories</span> Study Workspace</span>
        <span class="feature-pill"><span class="mi" style="font-size:16px; margin-right:4px;">inbox</span> Inbox Agent</span>
        <span class="feature-pill"><span class="mi" style="font-size:16px; margin-right:4px;">event_upcoming</span> Deadlines</span>
        <span class="feature-pill"><span class="mi" style="font-size:16px; margin-right:4px;">smart_toy</span> AI Assistant</span>
        <span class="feature-pill"><span class="mi" style="font-size:16px; margin-right:4px;">inventory_2</span> Library</span>
      </div>
    </div>
    """, unsafe_allow_html=True)


# ── Feature Cards (Material Symbols + .card class) ───────────────────────────
def _render_feature_cards():
    cards = [
        ("auto_stories", "Study Workspace", "Upload lectures, PDFs and slides. Get summaries, flashcards and quizzes.", "pages/01_Study_Workspace.py"),
        ("inventory_2", "Library", "Every summary saved. Search, filter and revisit anytime.", "pages/02_Library.py"),
        ("inbox", "Inbox Agent", "Query Gmail in plain English. Digest, summarise and prioritise.", "pages/03_Inbox_Agent.py"),
        ("event_upcoming", "Deadlines", "Track due dates and never miss a deadline.", "pages/04_Deadlines.py"),
    ]
    cols = st.columns(4)
    for col, (icon_name, title, desc, page_path) in zip(cols, cards):
        with col:
            st.markdown(
                f"""<div class="card" style="height: 100%;">
  <div class="icon-chip"><span class="mi">{icon_name}</span></div>
  <h4>{title}</h4>
  <p>{desc}</p>
</div>""",
                unsafe_allow_html=True,
            )
            st.page_link(page_path, label="Open", icon=":material/arrow_forward:", use_container_width=True)


# ── Auth UI ───────────────────────────────────────────────────────────────────
def _auth_ui():
    col_l, col_m, col_r = st.columns([1, 1.6, 1])
    with col_m:
        st.markdown('<div class="auth-card">', unsafe_allow_html=True)
        st.markdown('<div class="auth-title">Welcome Back <span class="mi" style="font-size:26px;">waving_hand</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="auth-subtitle">Sign in to your AgentDesk account</div>', unsafe_allow_html=True)

        # Error display
        if st.session_state.get("auth_error"):
            st.error(st.session_state["auth_error"], icon=":material/error:")

        # ── 1-Click Sign in with Google ──────────────────────────────────────
        from agentdesk.core.config import GOOGLE_OAUTH_CLIENT_ID
        from agentdesk.mail.gmail import get_gmail_auth_url
        if GOOGLE_OAUTH_CLIENT_ID and not GOOGLE_OAUTH_CLIENT_ID.startswith("13518186674-placeholder"):
            try:
                auth_url, auth_state = get_gmail_auth_url()
                st.session_state["oauth_state"] = auth_state
                st.link_button("Continue with Google", auth_url, icon=":material/public:", use_container_width=True, type="primary")
            except Exception as e:
                st.button("Continue with Google", icon=":material/public:", disabled=True, help=f"Google OAuth: {e}")

        # Guest login button
        if DEMO_MODE:
            st.info("Demo Mode — using simulated data, no real API calls.", icon=":material/science:")

        if st.button("Continue as Guest (Demo)", icon=":material/rocket_launch:", use_container_width=True, type="secondary"):
            st.session_state["user"] = {"email": "guest@agentdesk.app", "id": "demo-user"}
            st.session_state["access_token"] = "demo-token"
            st.session_state["auth_error"] = None
            st.rerun()

        st.markdown('<div class="divider-text">— or use email & password —</div>', unsafe_allow_html=True)

        tab_login, tab_signup = st.tabs([":material/key: Log in", ":material/sparkles: Sign up"])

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
                        st.success("Account created! Check your email for a confirmation link, then log in.", icon=":material/check_circle:")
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
            st.caption(":material/theater_comedy: Guest mode — data is session-only")
        else:
            st.caption(":material/lock: Signed in with Supabase")
        if st.button("Log out", icon=":material/logout:", use_container_width=True):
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
        st.info("You're browsing as a **Guest**. All features work with demo data. [Create a free account](#) to save your work permanently.", icon=":material/lightbulb:")
    else:
        st.success(f"Signed in as **{email_display}**. Your data is saved to Supabase.", icon=":material/lock:")

    _render_feature_cards()
else:
    _hero()
    st.divider()
    _auth_ui()
    st.divider()
    _render_feature_cards()
