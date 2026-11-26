"""theme.py — Warm light theme with terracotta accent for AgentDesk."""
from __future__ import annotations

import streamlit as st

# ── Palette Definitions ────────────────────────────────────────────────────────
PAGE_BG = "#FAF7F2"
SURFACE = "#FFFFFF"
BORDER = "#EAE2D6"
PRIMARY_ACCENT = "#C2410C"
ACCENT_HOVER = "#9A3412"
ACCENT_SOFT = "rgba(194,65,12,0.12)"
TEXT = "#292524"
MUTED_TEXT = "#78716C"
BTN_TEXT = "#FFFFFF"
SUCCESS = "#16A34A"
WARNING = "#D97706"
ERROR = "#DC2626"
SHADOW_SUBTLE = "0 1px 2px rgba(41,37,36,0.06)"

THEME_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0');

.mi {{
    font-family: 'Material Symbols Rounded';
    font-weight: normal;
    font-style: normal;
    font-size: 20px;
    line-height: 1;
    display: inline-block;
    vertical-align: middle;
    font-variation-settings: 'FILL' 0, 'wght' 400;
}}

.icon-chip {{
    width: 44px; height: 44px;
    border-radius: 12px;
    background: rgba(194, 65, 12, 0.12);
    display: flex; align-items: center; justify-content: center;
    margin-bottom: 0.7rem;
}}
.icon-chip .mi {{
    font-family: 'Material Symbols Rounded';
    font-size: 26px;
    color: #C2410C;
    font-variation-settings: 'FILL' 0, 'wght' 400;
    line-height: 1;
}}

/* ── CSS Variables ── */
:root {{
    --bg-page: {PAGE_BG};
    --surface: {SURFACE};
    --border: {BORDER};
    --primary: {PRIMARY_ACCENT};
    --primary-hover: {ACCENT_HOVER};
    --primary-soft: {ACCENT_SOFT};
    --text: {TEXT};
    --text-muted: {MUTED_TEXT};
    --btn-text: {BTN_TEXT};
    --success: {SUCCESS};
    --warning: {WARNING};
    --error: {ERROR};
    --shadow: {SHADOW_SUBTLE};
}}

/* ── Global Page Background & Text ── */
html, body, [data-testid="stAppViewContainer"], .main, .stApp {{
    background-color: var(--bg-page) !important;
    color: var(--text) !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
}}

.main .block-container {{
    background-color: transparent !important;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}}

/* ── Headings & Typography ── */
h1, h2, h3, h4, h5, h6 {{
    color: var(--text) !important;
    font-weight: 700 !important;
    letter-spacing: -0.01em !important;
}}

.stCaption, [data-testid="stCaptionContainer"], p.caption {{
    color: var(--text-muted) !important;
    font-size: 0.875rem !important;
}}

p, span, label, div {{
    color: var(--text);
}}

/* ── Sidebar (White surface, 1px right border, muted nav, soft terracotta active) ── */
[data-testid="stSidebar"],
section[data-testid="stSidebar"],
[data-testid="stSidebar"] > div:first-child {{
    background-color: var(--surface) !important;
    border-right: 1px solid var(--border) !important;
    box-shadow: none !important;
}}

[data-testid="stSidebar"] * {{
    color: var(--text);
}}

[data-testid="stSidebar"] hr {{
    border-color: var(--border) !important;
}}

/* Nav links in muted color */
[data-testid="stSidebarNav"] a,
[data-testid="stSidebarNavItems"] a,
[data-testid="stSidebarNavLink"],
[data-testid="stSidebarNav"] li a {{
    color: var(--text-muted) !important;
    font-weight: 500 !important;
    border-radius: 8px !important;
    padding: 0.45rem 0.75rem !important;
    margin: 0.15rem 0 !important;
    background-color: transparent !important;
    transition: all 0.15s ease !important;
}}

[data-testid="stSidebarNav"] a span,
[data-testid="stSidebarNavItems"] a span,
[data-testid="stSidebarNavLink"] span,
[data-testid="stSidebarNav"] li a span {{
    color: var(--text-muted) !important;
    font-weight: 500 !important;
}}

/* Nav link hover state */
[data-testid="stSidebarNav"] a:hover,
[data-testid="stSidebarNavItems"] a:hover,
[data-testid="stSidebarNavLink"]:hover,
[data-testid="stSidebarNav"] li a:hover {{
    background-color: var(--primary-soft) !important;
    color: var(--primary) !important;
}}

[data-testid="stSidebarNav"] a:hover span,
[data-testid="stSidebarNavItems"] a:hover span,
[data-testid="stSidebarNavLink"]:hover span,
[data-testid="stSidebarNav"] li a:hover span {{
    color: var(--primary) !important;
}}

/* Active page nav link */
[data-testid="stSidebarNav"] a[aria-current="page"],
[data-testid="stSidebarNavItems"] a[aria-current="page"],
[data-testid="stSidebarNavLink"][aria-current="page"],
[data-testid="stSidebarNav"] li a[aria-current="page"],
[data-testid="stSidebarNav"] li:has(a[aria-current="page"]) {{
    background-color: var(--primary-soft) !important;
    color: var(--primary) !important;
    font-weight: 600 !important;
}}

[data-testid="stSidebarNav"] a[aria-current="page"] span,
[data-testid="stSidebarNavItems"] a[aria-current="page"] span,
[data-testid="stSidebarNavLink"][aria-current="page"] span,
[data-testid="stSidebarNav"] li a[aria-current="page"] span {{
    color: var(--primary) !important;
    font-weight: 600 !important;
}}

/* ── Buttons (Terracotta background, white text, no border, 10px radius, 600 weight, darker on hover) ── */
.stButton > button,
.stFormSubmitButton > button,
.stDownloadButton > button,
div[data-testid="stLinkButton"] > a,
div[data-testid="stButton"] > button {{
    background-color: var(--primary) !important;
    color: var(--btn-text) !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.5rem 1.25rem !important;
    font-weight: 600 !important;
    font-size: 0.925rem !important;
    box-shadow: var(--shadow) !important;
    transition: background-color 0.15s ease, opacity 0.15s ease !important;
}}

.stButton > button:hover,
.stFormSubmitButton > button:hover,
.stDownloadButton > button:hover,
div[data-testid="stLinkButton"] > a:hover,
div[data-testid="stButton"] > button:hover {{
    background-color: var(--primary-hover) !important;
    color: var(--btn-text) !important;
    border: none !important;
}}

.stButton > button:focus,
.stFormSubmitButton > button:focus,
.stDownloadButton > button:focus,
div[data-testid="stLinkButton"] > a:focus,
div[data-testid="stButton"] > button:focus {{
    box-shadow: 0 0 0 2px var(--primary-soft) !important;
    border: none !important;
}}

.stButton > button *,
.stFormSubmitButton > button *,
.stDownloadButton > button *,
div[data-testid="stLinkButton"] > a *,
div[data-testid="stButton"] > button * {{
    color: var(--btn-text) !important;
}}

/* Disabled button state */
.stButton > button:disabled,
.stFormSubmitButton > button:disabled,
.stDownloadButton > button:disabled {{
    background-color: var(--border) !important;
    color: var(--text-muted) !important;
    cursor: not-allowed !important;
    box-shadow: none !important;
}}
.stButton > button:disabled * {{
    color: var(--text-muted) !important;
}}

/* ── Inputs (White background, 1px #EAE2D6 border, 10px radius, terracotta focus) ── */
div[data-baseweb="input"],
div[data-baseweb="base-input"],
div[data-baseweb="textarea"],
div[data-baseweb="select"] > div {{
    background-color: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--text) !important;
    box-shadow: none !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}}

div[data-baseweb="input"]:focus-within,
div[data-baseweb="base-input"]:focus-within,
div[data-baseweb="textarea"]:focus-within,
div[data-baseweb="select"] > div:focus-within {{
    border-color: var(--primary) !important;
    box-shadow: 0 0 0 1px var(--primary) !important;
}}

input.stTextInput,
textarea.stTextArea,
div[data-baseweb="input"] input,
div[data-baseweb="textarea"] textarea {{
    color: var(--text) !important;
    background-color: transparent !important;
}}

/* File uploader */
[data-testid="stFileUploader"] section {{
    background-color: var(--surface) !important;
    border: 1px dashed var(--border) !important;
    border-radius: 10px !important;
    padding: 1.25rem !important;
}}
[data-testid="stFileUploader"] section:hover {{
    border-color: var(--primary) !important;
}}

/* ── Tabs (Active tab terracotta text with a terracotta underline) ── */
button[data-baseweb="tab"] {{
    color: var(--text-muted) !important;
    font-weight: 500 !important;
    border-bottom: 2px solid transparent !important;
    background: transparent !important;
    padding: 0.5rem 1rem !important;
    transition: color 0.15s ease, border-color 0.15s ease !important;
}}

button[data-baseweb="tab"]:hover {{
    color: var(--primary) !important;
}}

button[data-baseweb="tab"][aria-selected="true"] {{
    color: var(--primary) !important;
    border-bottom: 2px solid var(--primary) !important;
    font-weight: 600 !important;
}}

button[data-baseweb="tab"][aria-selected="true"] p,
button[data-baseweb="tab"][aria-selected="true"] span {{
    color: var(--primary) !important;
    font-weight: 600 !important;
}}

/* ── Reusable Classes ── */
.card, .agd-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.4rem;
    color: var(--text);
    box-shadow: var(--shadow);
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}}

.card:hover, .agd-card:hover {{
    border-color: var(--primary);
    transform: translateY(-2px);
    box-shadow: var(--shadow);
}}

.card h4 {{
    color: #292524 !important;
    font-weight: 600 !important;
    margin: 0 0 0.5rem 0 !important;
}}

.card p {{
    color: #78716C !important;
    font-size: 0.9rem !important;
    line-height: 1.4 !important;
    margin: 0 0 1rem 0 !important;
}}

.banner {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 4px solid var(--primary);
    border-radius: 8px;
    padding: 0.75rem 1.2rem;
    color: var(--text);
    margin-bottom: 1rem;
}}

.app-title {{
    color: var(--primary) !important;
    font-weight: 800 !important;
    font-size: 2.6rem !important;
    line-height: 1.2 !important;
    margin-bottom: 0.3rem !important;
}}

.app-sub, .agd-muted {{
    color: var(--text-muted) !important;
    font-size: 1.15rem;
    line-height: 1.5;
}}

.feature-pill, .agd-chip {{
    display: inline-block;
    background: var(--primary-soft);
    color: var(--primary);
    border: 1px solid rgba(194,65,12,0.25);
    border-radius: 999px;
    padding: 0.2rem 0.75rem;
    font-size: 0.8rem;
    font-weight: 600;
    margin: 0.2rem;
}}

/* Auth Card (Light theme) */
.auth-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 2.5rem 2rem;
    max-width: 460px;
    margin: 0 auto;
    box-shadow: var(--shadow);
}}
.auth-title {{
    font-size: 1.8rem;
    font-weight: 700;
    color: var(--primary);
    margin-bottom: 0.25rem;
    text-align: center;
}}
.auth-subtitle {{
    color: var(--text-muted);
    text-align: center;
    margin-bottom: 1.5rem;
    font-size: 0.95rem;
}}
.divider-text {{
    text-align: center;
    color: var(--text-muted);
    font-size: 0.85rem;
    margin: 0.8rem 0;
}}

/* Expander, Divider, Metrics Clean-up */
[data-testid="stExpander"] {{
    background-color: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
}}
hr {{
    border-color: var(--border) !important;
}}
[data-testid="stMetricValue"] {{
    color: var(--primary) !important;
    font-weight: 700 !important;
}}
[data-testid="stMetricLabel"] {{
    color: var(--text-muted) !important;
}}
</style>
"""


def apply_theme() -> None:
    """Inject the warm light theme with terracotta accent CSS into the Streamlit app."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)


# Backwards compatibility alias
inject_theme = apply_theme


def card(content: str) -> None:
    """Render content inside a rounded card div."""
    st.markdown(f'<div class="card">{content}</div>', unsafe_allow_html=True)


def chip(label: str) -> str:
    """Return an inline chip HTML string."""
    return f'<span class="feature-pill">{label}</span>'


def muted(text: str) -> str:
    """Return a muted text HTML string."""
    return f'<span class="app-sub">{text}</span>'
