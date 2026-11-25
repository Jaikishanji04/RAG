"""Theme and global CSS injection for AgentDesk."""
from __future__ import annotations

import streamlit as st

# ── Colour palette ─────────────────────────────────────────────────────────────
DARK_TEAL   = "#0D7377"
TEAL        = "#14A085"
CREAM       = "#FAF7F2"
TERRACOTTA  = "#C0633E"
CARD_BG     = "#FFFFFF"
MUTED_TEXT  = "#6B7280"

CSS = f"""
<style>
/* ── Sidebar ── */
[data-testid="stSidebar"] {{
    background-color: {DARK_TEAL};
    color: white;
}}
[data-testid="stSidebar"] * {{ color: white !important; }}
[data-testid="stSidebar"] a:hover {{ opacity: 0.8; }}

/* ── Main background ── */
.main .block-container {{
    background-color: {CREAM};
    padding-top: 2rem;
    border-radius: 12px;
}}

/* ── Primary buttons ── */
.stButton > button {{
    background-color: {TERRACOTTA} !important;
    color: white !important;
    border: none;
    border-radius: 8px;
    padding: 0.4rem 1.2rem;
    font-weight: 600;
}}
.stButton > button:hover {{ opacity: 0.88; }}

/* ── Cards ── */
.agd-card {{
    background: {CARD_BG};
    border-radius: 12px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 1rem;
    box-shadow: 0 1px 4px rgba(0,0,0,0.08);
}}

/* ── Muted text ── */
.agd-muted {{ color: {MUTED_TEXT}; font-size: 0.85rem; }}

/* ── Metric chips ── */
.agd-chip {{
    display: inline-block;
    background: {TEAL}22;
    color: {TEAL};
    border-radius: 999px;
    padding: 0.1rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 600;
    margin: 0 0.2rem 0.2rem 0;
}}
</style>
"""


def inject_theme() -> None:
    """Call once at the top of every page."""
    st.markdown(CSS, unsafe_allow_html=True)


def card(content: str) -> None:
    """Render content inside a rounded card div."""
    st.markdown(f'<div class="agd-card">{content}</div>', unsafe_allow_html=True)


def chip(label: str) -> str:
    return f'<span class="agd-chip">{label}</span>'


def muted(text: str) -> str:
    return f'<span class="agd-muted">{text}</span>'
