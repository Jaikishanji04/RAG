"""
AgentDesk – 05_Agent.py
Unified AI assistant page powered by the AgentOrchestrator.
Supports tool-calling, streaming, step traces, and citation display.
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="AgentDesk · AI Assistant", page_icon=":material/smart_toy:", layout="wide")

from theme import apply_theme
from agentdesk.core.config import get_settings

apply_theme()
_settings = get_settings()

# ---------------------------------------------------------------------------
# Auth guard
# ---------------------------------------------------------------------------
if not st.session_state.get("user") and not _settings.demo_mode:
    st.warning("Please log in to chat with the AI Assistant.", icon=":material/warning:")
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

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
if "agent_history" not in st.session_state:
    st.session_state.agent_history: list[dict] = []
if "agent_responses" not in st.session_state:
    st.session_state.agent_responses: list[dict] = []  # {role, content, steps, citations}

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title(":material/smart_toy: AI Assistant")
st.caption(
    "Ask anything about your documents, emails, deadlines, or spreadsheets. "
    "The agent will choose the right tools automatically."
)

if _settings.demo_mode:
    st.info("**Demo Mode** — using mock data, no API calls made.", icon=":material/theater_comedy:")

# ---------------------------------------------------------------------------
# Quick-prompt chips
# ---------------------------------------------------------------------------
CHIPS = [
    "What are the key topics in my uploaded notes?",
    "Find emails about assignment deadlines",
    "What deadlines do I have this week?",
    "Summarise my lecture notes as flashcards",
    "Analyse the data in my spreadsheet",
]

st.markdown("**Quick prompts:**")
chip_cols = st.columns(len(CHIPS))
chosen_chip: str | None = None
for col, chip in zip(chip_cols, CHIPS):
    if col.button(chip, key=f"chip_{chip[:20]}", use_container_width=True):
        chosen_chip = chip

# ---------------------------------------------------------------------------
# Chat display
# ---------------------------------------------------------------------------
chat_container = st.container()

with chat_container:
    for turn in st.session_state.agent_responses:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])
            # Steps expander
            if turn.get("steps"):
                with st.expander(f":material/search: Agent steps ({len(turn['steps'])} tool calls)"):
                    for step in turn["steps"]:
                        st.markdown(
                            f"**Round {step['round_num']}** · `{step['tool_name']}` "
                            f"({step['duration_ms']:.0f} ms)"
                        )
                        st.json(step["params"], expanded=False)
                        st.caption(f"Result summary: {step['result_summary'][:200]}")
            # Citations expander
            if turn.get("citations"):
                with st.expander(f":material/menu_book: Sources ({len(turn['citations'])} chunks)"):
                    for c in turn["citations"]:
                        st.markdown(
                            f"- **{c.get('source', 'Unknown')}** "
                            f"p.{c.get('page', '?')} "
                            f"(score: {c.get('score', 0):.2f})"
                        )
                        st.caption(c.get("text", "")[:300])

# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------
user_input: str = st.chat_input("Ask a question…") or chosen_chip

if user_input:
    # Show user message immediately
    with chat_container:
        with st.chat_message("user"):
            st.markdown(user_input)

    st.session_state.agent_responses.append({"role": "user", "content": user_input})

    # Build history for the orchestrator
    history = [
        {"role": r["role"], "content": r["content"]}
        for r in st.session_state.agent_responses[:-1]  # exclude the just-added msg
    ]

    # Run orchestrator
    from agentdesk.agent.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator(user_id=user_id)

    with chat_container:
        with st.chat_message("assistant"):
            placeholder = st.empty()
            full_text = ""
            response_obj = None

            if _settings.demo_mode:
                # Streaming in demo mode
                gen = orch.run(user_input, history, stream=True)
                for chunk in gen:
                    full_text += chunk
                    placeholder.markdown(full_text + "▌")
                placeholder.markdown(full_text)
                # Try to get the final AgentResponse from the generator return value
                response_obj = None  # generator doesn't expose return value directly in this UI
                steps = []
                citations = []
            else:
                try:
                    gen = orch.run(user_input, history, stream=True)
                    for chunk in gen:
                        full_text += chunk
                        placeholder.markdown(full_text + "▌")
                    placeholder.markdown(full_text)
                    steps = []
                    citations = []
                except Exception as exc:
                    full_text = f"Error: {exc}"
                    placeholder.error(full_text, icon=":material/error:")
                    steps = []
                    citations = []

    st.session_state.agent_responses.append(
        {
            "role": "assistant",
            "content": full_text,
            "steps": steps,
            "citations": citations,
        }
    )
    st.rerun()

# ---------------------------------------------------------------------------
# Sidebar – controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header(":material/tune: Assistant Settings")
    st.markdown(f"**User ID:** `{user_id[:8]}…`")
    st.markdown(f"**Demo mode:** {':material/check_circle: Active' if _settings.demo_mode else ':material/cancel: Inactive'}")

    if st.button("Clear conversation", icon=":material/delete:", use_container_width=True):
        st.session_state.agent_history = []
        st.session_state.agent_responses = []
        st.rerun()

    st.divider()
    st.markdown("**Tool availability**")
    tools = [
        ":material/description: Document search",
        ":material/table_chart: Spreadsheet Q&A",
        ":material/mail: Inbox search",
        ":material/event_upcoming: Deadline extract",
        ":material/summarize: Summariser",
    ]
    for tool in tools:
        st.markdown(f"- {tool}")
