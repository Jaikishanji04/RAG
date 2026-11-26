"""06_Privacy_Terms.py — Privacy policy and terms of service."""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="Privacy & Terms · AgentDesk", page_icon=":material/shield:", layout="wide")

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from theme import apply_theme

apply_theme()

st.title(":material/shield: Privacy Policy & Terms of Service")
st.caption("Last updated: November 2026")

st.markdown("""
## What we access
- **Email (read-only):** When you connect Gmail, we request the `gmail.readonly` scope only.
  We read your emails solely to answer your questions and extract deadlines.
  We **never** send, delete or modify any email.
- **Files you upload:** Processed to extract text and generate summaries.
  Raw audio/video files are deleted after transcription by default.
- **Calendar (write, only on confirmation):** We create calendar events **only** when you explicitly
  click "Add to Calendar" after reviewing the extracted deadline.

## What we store
| Data | Retention |
|------|-----------|
| Email text (indexed, opt-in) | Until you delete or wipe |
| Summaries, notes, flashcards | Until you delete the library item |
| Transcript text, embeddings | Until you delete the item or your account |
| Raw audio / video files | Deleted after transcription (default) |
| OAuth refresh tokens | Encrypted at rest; deleted when you disconnect |

## Data isolation
Every database query is scoped to your user ID using Row Level Security (RLS).
No other user can access your data, files, or summaries.

## Your rights
- **Export:** Download all your data from Settings.
- **Delete:** Remove individual items or all your data from Settings.
- **Disconnect:** Revoke OAuth access at any time from Settings.

## Contact
For privacy questions, contact the project maintainer via the GitHub repository.
""")
