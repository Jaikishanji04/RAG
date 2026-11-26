"""01_Study_Workspace.py — Production Ingestion and RAG Study Assistant with Sandboxed Spreadsheet Q&A."""
from __future__ import annotations

import os
import pathlib
import re
import sys
import tempfile
import uuid

import pandas as pd
import streamlit as st

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from agentdesk.agent.table_qa import query_spreadsheet
from agentdesk.core.config import DEMO_MODE
from agentdesk.core.logging import get_logger
from agentdesk.core.quotas import QuotaExceededError, QuotaManager
from agentdesk.data.chunks_repo import ChunkRepository
from agentdesk.data.files_repo import FileRepository
from agentdesk.data.library_repo import LibraryRepository
from agentdesk.ingest.audio_video import transcribe_audio_file
from agentdesk.ingest.chunking import chunk_extracted_documents
from agentdesk.ingest.pdf import extract_pdf_pages
from agentdesk.ingest.pptx import extract_pptx_slides
from agentdesk.ingest.tabular import extract_tabular_data
from agentdesk.ingest.youtube import download_youtube_audio
from agentdesk.library.summarizer import generate_one_line_summary, generate_summary
from agentdesk.rag.citations import build_sources_expander_data, format_citation
from agentdesk.rag.embeddings import get_embeddings
from agentdesk.rag.retriever import HybridRetriever
from agentdesk.storage.filestore import get_filestore
from theme import apply_theme

logger = get_logger(__name__)

st.set_page_config(
    page_title="Study Workspace · AgentDesk",
    page_icon=":material/auto_stories:",
    layout="wide",
)
apply_theme()

# ── Authentication Check ──────────────────────────────────────────────────────
if not st.session_state.get("user"):
    st.warning("Please log in to access the Study Workspace.", icon=":material/warning:")
    if st.button("One-Click Quick Login", icon=":material/rocket_launch:", type="primary"):
        st.session_state["user"] = {"email": "admin@agentdesk.app", "id": "admin-user"}
        st.session_state["access_token"] = "admin-session"
        st.rerun()
    st.stop()

user = st.session_state["user"]
user_id = user.get("id", "demo-user") if isinstance(user, dict) else getattr(user, "id", "demo-user")
user_jwt = st.session_state.get("access_token")

# Initialize session state for workspace items
if "active_file_id" not in st.session_state:
    st.session_state["active_file_id"] = None
if "active_file_title" not in st.session_state:
    st.session_state["active_file_title"] = None
if "active_file_type" not in st.session_state:
    st.session_state["active_file_type"] = None
if "active_df" not in st.session_state:
    st.session_state["active_df"] = None
if "active_chunks" not in st.session_state:
    st.session_state["active_chunks"] = []
if "chat_messages" not in st.session_state:
    st.session_state["chat_messages"] = []
if "latest_summary" not in st.session_state:
    st.session_state["latest_summary"] = None
if "one_line_summary" not in st.session_state:
    st.session_state["one_line_summary"] = None
if "latest_flashcards" not in st.session_state:
    st.session_state["latest_flashcards"] = None
if "latest_quiz" not in st.session_state:
    st.session_state["latest_quiz"] = None
if "media_bytes" not in st.session_state:
    st.session_state["media_bytes"] = None
if "media_format" not in st.session_state:
    st.session_state["media_format"] = None
if "flashcard_idx" not in st.session_state:
    st.session_state["flashcard_idx"] = 0
if "milestones" not in st.session_state:
    st.session_state["milestones"] = []

# Header
st.title(":material/auto_stories: Study Workspace")
st.caption("Upload lectures, PDFs, presentations, audio/video, or spreadsheets (CSV/XLSX) to extract knowledge, study, or analyze data interactively.")

if DEMO_MODE:
    st.info("**Demo Mode Active** — Fast simulated processing and responses.", icon=":material/science:")

# ── Upload & Options Section ──────────────────────────────────────────────────
st.subheader("1. Ingest Content")
col_upload, col_opts = st.columns([2, 1])

with col_upload:
    uploaded_file = st.file_uploader(
        "Upload file (PDF, PPTX, MP3, WAV, MP4, CSV, XLSX)",
        type=["pdf", "pptx", "mp3", "wav", "m4a", "mp4", "mkv", "webm", "csv", "xlsx"],
        help="Max file size 1 GB (1024 MB)",
    )
    youtube_url = st.text_input("Or enter a YouTube video URL", placeholder="https://www.youtube.com/watch?v=...")

with col_opts:
    summary_type = st.selectbox(
        "Primary Study Output",
        ["Detailed Notes", "Short Summary", "Key Points", "Glossary", "Flashcards", "Quiz", "Timeline"],
        index=0,
    )
    language = st.selectbox(
        "Language",
        ["English", "Hindi", "Spanish", "French", "German"],
        index=0,
    )
    keep_original = st.checkbox(
        "Keep original file in storage",
        value=False,
        help="Default is unchecked to save storage space. Transcripts, notes, datasets and vector embeddings are always preserved.",
    )

process_btn = st.button("Process & Ingest Content", icon=":material/upload:", type="primary")

# ── Processing Pipeline ───────────────────────────────────────────────────────
if process_btn:
    if not uploaded_file and not youtube_url:
        st.error("Please upload a file or provide a YouTube URL.")
    else:
        progress_bar = st.progress(0, text="Initializing ingestion...")
        status_text = st.empty()

        try:
            # 1. Quota Validation
            status_text.text("Validating quotas and file constraints...")
            progress_bar.progress(10)
            quota_mgr = QuotaManager(user_id=user_id, config={"max_file_size_mb": 1024, "max_storage_mb": 4096})
            file_bytes = uploaded_file.getvalue() if uploaded_file else b""
            quota_mgr.validate_upload(len(file_bytes))

            # 2. Ingestion & Text Extraction
            extracted_items: list[dict] = []
            source_type = "pdf"
            file_title = "Document"
            duration_str = None
            page_count = None
            loaded_df: pd.DataFrame | None = None

            if youtube_url:
                source_type = "youtube"
                status_text.text("Downloading YouTube audio and metadata via yt-dlp...")
                progress_bar.progress(25)
                audio_path, yt_meta = download_youtube_audio(youtube_url)
                file_title = yt_meta.get("title", "YouTube Video")
                duration_str = yt_meta.get("duration_string", "Video")

                status_text.text("Transcribing audio with Whisper...")
                progress_bar.progress(40)
                extracted_items = transcribe_audio_file(audio_path)
                try:
                    os.remove(audio_path)
                except Exception:
                    pass

            elif uploaded_file:
                fname = uploaded_file.name
                file_title = fname
                ext = fname.split(".")[-1].lower()

                if ext in ["mp3", "wav", "m4a", "mp4", "mkv", "webm"]:
                    source_type = "video" if ext in ["mp4", "mkv", "webm"] else "audio"
                    st.session_state["media_bytes"] = file_bytes
                    st.session_state["media_format"] = ext
                    status_text.text(f"Extracting audio from {fname} with ffmpeg & transcribing with Whisper...")
                    progress_bar.progress(35)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}") as tmp:
                        tmp.write(file_bytes)
                        tmp_path = tmp.name
                    try:
                        extracted_items = transcribe_audio_file(tmp_path)
                    finally:
                        try:
                            os.remove(tmp_path)
                        except Exception:
                            pass

                elif ext == "pdf":
                    source_type = "pdf"
                    status_text.text("Extracting text and structure per page with PyMuPDF...")
                    progress_bar.progress(35)
                    extracted_items = extract_pdf_pages(file_bytes)
                    page_count = len(extracted_items)

                elif ext == "pptx":
                    source_type = "pptx"
                    status_text.text("Extracting slides from PowerPoint presentation...")
                    progress_bar.progress(35)
                    extracted_items = extract_pptx_slides(file_bytes)
                    page_count = len(extracted_items)

                elif ext in ["csv", "xlsx"]:
                    source_type = "sheet"
                    status_text.text("Extracting spreadsheet data with pandas...")
                    progress_bar.progress(35)
                    tab_data = extract_tabular_data(file_bytes, fname)
                    extracted_items = [{"page": 1, "text": tab_data["text_summary"]}]
                    page_count = tab_data["row_count"]
                    loaded_df = tab_data["df"]

            if not extracted_items:
                st.error("No readable text could be extracted from the file.")
                st.stop()

            # 3. Chunking & 10% Interval Milestone Computation
            status_text.text("Chunking text & computing 10% interval milestones...")
            progress_bar.progress(55)
            file_id = str(uuid.uuid4())
            chunks = chunk_extracted_documents(extracted_items, source_type, user_id, file_id)

            from agentdesk.ingest.audio_video import compute_ten_percent_milestones
            if source_type in ["audio", "video"] and extracted_items:
                tot_dur = (
                    extracted_items[-1].get("duration_total")
                    or (extracted_items[-1].get("seconds", 60.0) + 15.0)
                )
                computed_ms = compute_ten_percent_milestones(extracted_items, tot_dur)
            else:
                pseudo_segs = [
                    {"seconds": float(idx * 30), "text": (it.get("text") or it.get("content", ""))}
                    for idx, it in enumerate(extracted_items)
                ]
                computed_ms = compute_ten_percent_milestones(pseudo_segs, float(max(1, len(pseudo_segs) * 30)))
            st.session_state["milestones"] = computed_ms

            # 4. Vector Embeddings (BAAI/bge-m3, 1024 dims)
            status_text.text("Generating vector embeddings (BAAI/bge-m3, 1024 dims)...")
            progress_bar.progress(70)
            chunk_texts = [c["content"] for c in chunks]
            embeddings = get_embeddings(chunk_texts)
            for c, emb in zip(chunks, embeddings):
                c["embedding"] = emb

            # 5. Summarization & Study Output Generation
            status_text.text(f"Generating {summary_type}, flashcards & quiz in parallel...")
            progress_bar.progress(85)
            full_text = "\n\n".join(chunk_texts)
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
                future_oneline = executor.submit(generate_one_line_summary, full_text, title=file_title)
                future_primary = executor.submit(generate_summary, full_text, kind=summary_type, language=language)
                future_fc = executor.submit(generate_summary, full_text, kind="flashcards", language=language)
                future_quiz = executor.submit(generate_summary, full_text, kind="quiz", language=language)

                one_line_summary = future_oneline.result()
                primary_summary = future_primary.result()
                flashcards = future_fc.result()
                quiz = future_quiz.result()

            # 6. Storage & Database Persistence
            status_text.text("Saving knowledge, summaries, and embeddings to Library...")
            progress_bar.progress(95)

            filestore = get_filestore()
            storage_path = f"{user_id}/{file_id}_{file_title}"

            if keep_original and uploaded_file:
                filestore.upload(file_bytes, storage_path)
            else:
                storage_path = None

            files_repo = FileRepository(user_jwt)
            files_repo.create_file_record(
                user_id=user_id,
                filename=file_title,
                file_type=source_type,
                file_size=len(file_bytes),
                storage_path=storage_path,
                metadata={"duration": duration_str, "page_count": page_count},
            )

            chunks_repo = ChunkRepository(user_jwt)
            chunks_repo.insert_chunks(chunks)

            lib_repo = LibraryRepository(user_jwt)
            lib_item = lib_repo.create_library_item(
                user_id=user_id,
                title=file_title,
                source_type=source_type,
                file_id=file_id,
                source_url=youtube_url,
                duration=duration_str,
                page_count=page_count,
                language=language,
            )
            lib_repo.add_summary(lib_item["id"], user_id, summary_type.lower().replace(" ", "_"), primary_summary)
            lib_repo.add_summary(lib_item["id"], user_id, "flashcards", flashcards)
            lib_repo.add_summary(lib_item["id"], user_id, "quiz", quiz)

            # Store in session state for instant interaction
            st.session_state["active_file_id"] = file_id
            st.session_state["active_file_title"] = file_title
            st.session_state["active_file_type"] = source_type
            st.session_state["active_df"] = loaded_df
            st.session_state["active_chunks"] = chunks
            st.session_state["one_line_summary"] = one_line_summary
            st.session_state["latest_summary"] = primary_summary
            st.session_state["latest_flashcards"] = flashcards
            st.session_state["latest_quiz"] = quiz
            st.session_state["chat_messages"] = [
                {
                    "role": "assistant",
                    "content": f"I've processed **{file_title}**! You can review the study outputs below or ask me any question.",
                    "sources": [],
                }
            ]

            progress_bar.progress(100)
            status_text.empty()
            st.success(f"Successfully ingested **{file_title}**! Added to your Library.", icon=":material/celebration:")

        except QuotaExceededError as qe:
            st.error(f"Quota Limit: {qe}", icon=":material/block:")
        except Exception as exc:
            logger.exception("Processing pipeline error: %s", exc)
            st.error(f"Ingestion Error: {exc}", icon=":material/error:")

# ── Sandboxed Spreadsheet Q&A Section (when active file is a sheet) ───────────
active_df = st.session_state.get("active_df")
if active_df is not None:
    st.divider()
    st.subheader(f":material/analytics: Spreadsheet Analyst: {st.session_state.get('active_file_title', 'Dataset')}")
    st.caption("Ask questions in natural language. The LLM writes Python/pandas code executed in an isolated, secure sandbox.")

    # Table preview expander
    with st.expander(f":material/visibility: View Dataset Preview ({len(active_df)} rows, {len(active_df.columns)} columns)", expanded=False):
        st.dataframe(active_df.head(50), use_container_width=True)

    sheet_col1, sheet_col2 = st.columns([3, 1])
    with sheet_col1:
        sheet_query = st.text_input(
            "Ask a data question",
            placeholder="e.g. 'What is the average score?', 'Show top 5 records by revenue', 'Summarize values by category'",
            key="sheet_query_input",
        )
    with sheet_col2:
        st.write("") # spacing
        run_sheet_btn = st.button("Run Data Query", icon=":material/bolt:", type="primary", key="run_sheet_query")

    if run_sheet_btn and sheet_query:
        with st.spinner("Analyzing data in sandboxed environment..."):
            qa_res = query_spreadsheet(active_df, sheet_query)

            if qa_res["success"]:
                st.markdown(f"**Explanation:** {qa_res['explanation']}")

                # Render result based on type
                res = qa_res["result"]
                res_type = qa_res["result_type"]

                if res_type in ["dataframe", "series"] and isinstance(res, (pd.DataFrame, pd.Series)):
                    st.dataframe(res, use_container_width=True)
                    # Automatically render a chart if there are 2 columns (categorical + numeric)
                    if isinstance(res, pd.DataFrame) and len(res.columns) >= 2:
                        try:
                            num_cols = res.select_dtypes(include="number").columns
                            if len(num_cols) > 0:
                                st.bar_chart(res.set_index(res.columns[0])[num_cols[0]])
                        except Exception:
                            pass
                elif res_type == "scalar":
                    st.metric(label="Calculated Result", value=str(res))
                elif qa_res["stdout"]:
                    st.code(qa_res["stdout"])

                # Expandable code trace
                with st.expander(":material/build: View Sandboxed Python Code"):
                    st.code(qa_res["code"], language="python")
            else:
                st.error(f"Execution Error: {qa_res['error']}", icon=":material/error:")
                with st.expander(":material/build: View Code"):
                    st.code(qa_res["code"], language="python")

# ── Study Outputs Display ─────────────────────────────────────────────────────
if st.session_state.get("latest_summary") or st.session_state.get("active_chunks"):
    st.divider()
    active_title = st.session_state.get("active_file_title", "Document")
    st.subheader(f":material/menu_book: Study Outputs: {active_title}")

    # Ensure one-line summary exists
    if not st.session_state.get("one_line_summary") and st.session_state.get("active_chunks"):
        all_txt = "\n\n".join([c.get("content", "") for c in st.session_state["active_chunks"]])
        st.session_state["one_line_summary"] = generate_one_line_summary(all_txt, title=active_title)

    # 1. High-Impact Executive Summary Callout
    one_liner = st.session_state.get("one_line_summary")
    if one_liner:
        st.info(f"**What This Content Is All About (Executive Overview):**\n\n> *\"{one_liner}\"*", icon=":material/ads_click:")

    # 2. Source Media Player (Audio / Video) if media was uploaded
    if st.session_state.get("media_bytes"):
        with st.expander(":material/play_circle: Source Media Player (Audio / Video)", expanded=False):
            m_fmt = st.session_state.get("media_format", "mp3")
            if m_fmt in ["mp4", "mkv", "webm"]:
                st.video(st.session_state["media_bytes"], format=f"video/{m_fmt}")
            else:
                st.audio(st.session_state["media_bytes"], format=f"audio/{m_fmt}")

    # 3. Action Toolbar (Download Notes, Transcript, Switch View)
    col_dl1, col_dl2, col_switch, col_btn = st.columns([1.2, 1.2, 1.6, 1])
    with col_dl1:
        st.download_button(
            "Download Notes (.md)",
            data=st.session_state.get("latest_summary", ""),
            file_name=f"{active_title}_notes.md",
            mime="text/markdown",
            icon=":material/download:",
            use_container_width=True,
        )
    with col_dl2:
        transcript_content = "\n\n".join([
            f"[{c.get('metadata', {}).get('location', f'Chunk {i+1}')}]\n{c.get('content')}"
            for i, c in enumerate(st.session_state.get("active_chunks", []))
        ])
        st.download_button(
            "Export Transcript (.txt)",
            data=transcript_content,
            file_name=f"{active_title}_transcript.txt",
            mime="text/plain",
            icon=":material/description:",
            use_container_width=True,
        )
    with col_switch:
        new_view = st.selectbox(
            "Switch Study View",
            ["Detailed Notes", "Short Summary", "Key Points", "Glossary", "Timeline"],
            label_visibility="collapsed",
            key="switch_study_view_select",
        )
    with col_btn:
        if st.button("Generate View", icon=":material/refresh:", use_container_width=True):
            with st.spinner(f"Generating {new_view}..."):
                all_txt = "\n\n".join([c.get("content", "") for c in st.session_state.get("active_chunks", [])])
                st.session_state["latest_summary"] = generate_summary(all_txt, kind=new_view, language=language)
                st.rerun()

    out_tab1, out_tab2, out_tab3, out_tab4, out_tab5 = st.tabs([
        ":material/description: Summary & Notes",
        ":material/style: Flashcards",
        ":material/help: Quiz",
        ":material/timer: 10% Interval Timeline",
        ":material/menu_book: Full Text / Transcripts",
    ])

    with out_tab1:
        st.markdown(st.session_state.get("latest_summary", "No summary available."))

    with out_tab2:
        raw_fc = st.session_state.get("latest_flashcards", "")
        # Parse into topic cards or structured Q&A cards
        parsed_topic_cards: list[dict[str, str]] = []
        parsed_qa_cards: list[tuple[str, str]] = []

        for card_raw in raw_fc.split("---"):
            card_clean = card_raw.strip()
            if not card_clean:
                continue

            if "**Topic**:" in card_clean:
                top_m = re.search(r"\*\*Topic\*\*:\s*(.+?)(?=\*\*|$)", card_clean)
                def_m = re.search(r"\*\*Key Concept & Definition\*\*:\s*(.+?)(?=\*\*|$)", card_clean, re.DOTALL)
                mech_m = re.search(r"\*\*Core Mechanism & Principles\*\*:\s*(.+?)(?=\*\*|$)", card_clean, re.DOTALL)
                take_m = re.search(r"\*\*Practical Application & Takeaway\*\*:\s*(.+)", card_clean, re.DOTALL)

                parsed_topic_cards.append({
                    "topic": top_m.group(1).strip() if top_m else "Core Concept",
                    "definition": def_m.group(1).strip() if def_m else card_clean,
                    "mechanism": mech_m.group(1).strip() if mech_m else "",
                    "takeaway": take_m.group(1).strip() if take_m else "",
                })
            else:
                q_match = re.search(r"\*\*Q\*\*:\s*(.+?)(?=\*\*A\*\*|$)", card_clean, re.DOTALL)
                a_match = re.search(r"\*\*A\*\*:\s*(.+)", card_clean, re.DOTALL)
                if q_match and a_match:
                    parsed_qa_cards.append((q_match.group(1).strip(), a_match.group(1).strip()))

        if parsed_topic_cards:
            fc_idx = st.session_state.get("flashcard_idx", 0)
            if fc_idx >= len(parsed_topic_cards):
                fc_idx = 0
                st.session_state["flashcard_idx"] = 0

            tc = parsed_topic_cards[fc_idx]
            st.caption(f"Topic-Wised Revision Card · Card {fc_idx + 1} of {len(parsed_topic_cards)}")
            st.info(f"### :material/style: Topic: {tc['topic']}\n\n**:material/push_pin: Concept & Definition:**\n{tc['definition']}")
            with st.expander(":material/lightbulb: Reveal Core Principles, Mechanism & Takeaways", expanded=False):
                if tc["mechanism"]:
                    st.markdown(f"**:material/settings: Mechanism & Core Principles:**\n{tc['mechanism']}")
                if tc["takeaway"]:
                    st.markdown(f"**:material/lightbulb: Practical Application & Exam Note:**\n{tc['takeaway']}")

            c_prev, c_next, _ = st.columns([1, 1, 3])
            with c_prev:
                if st.button("Previous", icon=":material/arrow_back:", disabled=(fc_idx == 0), key="fc_prev_btn"):
                    st.session_state["flashcard_idx"] = max(0, fc_idx - 1)
                    st.rerun()
            with c_next:
                if st.button("Next", icon=":material/arrow_forward:", disabled=(fc_idx == len(parsed_topic_cards) - 1), key="fc_next_btn"):
                    st.session_state["flashcard_idx"] = min(len(parsed_topic_cards) - 1, fc_idx + 1)
                    st.rerun()

            with st.expander(":material/list_alt: View All Topic Cards in List Mode"):
                for i, tc_item in enumerate(parsed_topic_cards, 1):
                    st.markdown(f"### {i}. :material/style: Topic: {tc_item['topic']}")
                    st.markdown(f"**:material/push_pin: Definition:** {tc_item['definition']}")
                    if tc_item["mechanism"]:
                        st.markdown(f"**:material/settings: Mechanism:** {tc_item['mechanism']}")
                    if tc_item["takeaway"]:
                        st.markdown(f"**:material/lightbulb: Takeaway:** {tc_item['takeaway']}")
                    st.divider()

        elif parsed_qa_cards:
            fc_idx = st.session_state.get("flashcard_idx", 0)
            if fc_idx >= len(parsed_qa_cards):
                fc_idx = 0
                st.session_state["flashcard_idx"] = 0

            st.caption(f"Interactive Flashcard Practicer · Card {fc_idx + 1} of {len(parsed_qa_cards)}")
            st.info(f"### :material/help: {parsed_qa_cards[fc_idx][0]}")
            with st.expander(":material/lightbulb: Reveal Answer", expanded=False):
                st.success(f"**Answer:** {parsed_qa_cards[fc_idx][1]}", icon=":material/check_circle:")

            c_prev, c_next, _ = st.columns([1, 1, 3])
            with c_prev:
                if st.button("Previous", icon=":material/arrow_back:", disabled=(fc_idx == 0), key="fc_prev_btn"):
                    st.session_state["flashcard_idx"] = max(0, fc_idx - 1)
                    st.rerun()
            with c_next:
                if st.button("Next", icon=":material/arrow_forward:", disabled=(fc_idx == len(parsed_qa_cards) - 1), key="fc_next_btn"):
                    st.session_state["flashcard_idx"] = min(len(parsed_topic_cards) - 1, fc_idx + 1)
                    st.rerun()

            with st.expander(":material/list_alt: View All Flashcards in List Mode"):
                for i, (q, a) in enumerate(parsed_qa_cards, 1):
                    st.markdown(f"**{i}. Question:** {q}\n\n**Answer:** {a}\n\n---")
        else:
            st.markdown(raw_fc or "No flashcards generated.")

    with out_tab3:
        st.markdown(st.session_state.get("latest_quiz", "No quiz generated."))

    with out_tab4:
        st.subheader(":material/timer: 10% Interval Timeline & Spoken Milestones")
        st.caption("Chronological breakdown across every 10% progression milestone, with exact spoken excerpts:")
        milestones = st.session_state.get("milestones", [])
        if milestones:
            for m in milestones:
                pct = m.get("percent", "0%")
                pct_num = m.get("percent_num", 0)
                ts = m.get("timestamp", "00:00")
                spoken = m.get("spoken_text", "").strip()

                col_badge, col_prog = st.columns([1, 4])
                with col_badge:
                    st.markdown(f"#### :material/location_on: `{ts}` ({pct})")
                with col_prog:
                    st.progress(pct_num / 100.0)

                if spoken:
                    st.markdown(f"**:material/record_voice_over: Spoken Context at {pct} Milestone:**")
                    st.info(f"\"{spoken}\"")
                st.divider()
        else:
            st.info("No interval milestones generated. Ingest a video/audio file or select 'Timeline' from the Switch Study View toolbar above.", icon=":material/info:")

    with out_tab5:
        st.caption("Extracted chunks with source anchors:")
        search_kw = st.text_input(
            "Filter transcript / sections by keyword",
            placeholder="Type keyword to filter (e.g. Douglas, Moon, training)...",
            key="transcript_search_input",
        )
        chunks_to_show = st.session_state.get("active_chunks", [])
        if search_kw.strip():
            chunks_to_show = [c for c in chunks_to_show if search_kw.lower() in c.get("content", "").lower()]
            st.caption(f"Showing {len(chunks_to_show)} matching sections:")

        for c in chunks_to_show:
            loc = c.get("metadata", {}).get("location", f"Chunk {c.get('chunk_index')}")
            st.markdown(f"**`{loc}`**")
            st.markdown(f"> {c.get('content')}")
            st.divider()

# ── Interactive RAG Chat Section ──────────────────────────────────────────────
st.divider()
st.subheader(":material/chat: Interactive RAG Assistant")
st.caption("Ask questions with citations and verified evidence retrieval.")

for msg in st.session_state["chat_messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander(":material/search: View Retrieved Sources"):
                for s in msg["sources"]:
                    st.markdown(f"**[{s['filename']} · {s['location']}]** (Score: `{s['score']}`)")
                    st.caption(s["content"])

if prompt := st.chat_input("Ask a question about this content..."):
    st.session_state["chat_messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Searching document & generating answer with citations..."):
            retriever = HybridRetriever(user_id=user_id)
            active_file_id = st.session_state.get("active_file_id")
            local_chunks = st.session_state.get("active_chunks", [])

            retrieved = retriever.retrieve(
                query=prompt,
                file_ids=[active_file_id] if active_file_id else None,
                top_k=4,
                local_chunks=local_chunks if local_chunks else None,
            )

            if not retrieved:
                answer = "I could not find any relevant information in the uploaded document to answer your question."
                sources_data = []
            else:
                file_title_map = {active_file_id: st.session_state.get("active_file_title", "Document")}
                context_blocks = []
                for idx, c in enumerate(retrieved):
                    citation_tag = format_citation(c, file_title_map)
                    context_blocks.append(f"Source {idx+1} {citation_tag}:\n{c.get('content')}")

                context_str = "\n\n---\n\n".join(context_blocks)
                rag_prompt = (
                    f"Answer the question based ONLY on the following sources. "
                    f"Cite sources using [Filename · Location] notation when referencing facts. "
                    f"If the sources do not contain the answer, say you don't have enough information.\n\n"
                    f"Sources:\n{context_str}\n\n"
                    f"Question: {prompt}"
                )

                if DEMO_MODE:
                    answer = (
                        f"Based on the provided document, here is the answer to your question:\n\n"
                        f"{retrieved[0].get('content')[:220]}... {format_citation(retrieved[0], file_title_map)}"
                    )
                else:
                    from agentdesk.library.summarizer import _call_llm
                    answer = _call_llm(rag_prompt)

                if not answer:
                    # Robust fallback if cloud LLM is down
                    top_chunk = retrieved[0]
                    loc_name = top_chunk.get("metadata", {}).get("location", "the document")
                    answer = (
                        f"**Relevant evidence retrieved from {loc_name}:**\n\n"
                        f"{top_chunk.get('content')}\n\n"
                        f"> *Source: {format_citation(top_chunk, file_title_map)}*"
                    )

                sources_data = build_sources_expander_data(retrieved, file_title_map)

            st.markdown(answer)
            if sources_data:
                with st.expander(":material/search: View Retrieved Sources"):
                    for s in sources_data:
                        st.markdown(f"**[{s['filename']} · {s['location']}]** (Score: `{s['score']}`)")
                        st.caption(s["content"])

            st.session_state["chat_messages"].append({
                "role": "assistant",
                "content": answer,
                "sources": sources_data,
            })
