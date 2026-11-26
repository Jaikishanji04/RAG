"""agentdesk/ui/theme.py — Re-exports theme for agentdesk.ui namespace."""
from __future__ import annotations

import sys
import pathlib

root_dir = str(pathlib.Path(__file__).resolve().parents[2])
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from theme import (
    apply_theme,
    inject_theme,
    card,
    chip,
    muted,
    THEME_CSS,
    PAGE_BG,
    SURFACE,
    BORDER,
    PRIMARY_ACCENT,
    ACCENT_HOVER,
    ACCENT_SOFT,
    TEXT,
    MUTED_TEXT,
    BTN_TEXT,
    SUCCESS,
    WARNING,
    ERROR,
)

# Backwards compatibility names
DARK_TEAL = ACCENT_HOVER
TEAL = PRIMARY_ACCENT
CREAM = PAGE_BG
TERRACOTTA = PRIMARY_ACCENT
CARD_BG = SURFACE
MUTED_TEXT = MUTED_TEXT
CSS = THEME_CSS

__all__ = [
    "apply_theme",
    "inject_theme",
    "card",
    "chip",
    "muted",
    "THEME_CSS",
    "DARK_TEAL",
    "TEAL",
    "CREAM",
    "TERRACOTTA",
    "CARD_BG",
    "MUTED_TEXT",
    "CSS",
]
