"""01_Study_Workspace.py — Production Ingestion and RAG Study Assistant with Sandboxed Spreadsheet Q&A."""
from __future__ import annotations

import os
import pathlib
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
from agentdesk.library.summarizer import generate_summary
from agentdesk.rag.citations import build_sources_expander_data, format_citation
from agentdesk.rag.embeddings import get_embeddings
from agentdesk.rag.retriever import HybridRetriever
from agentdesk.storage.filestore import get_filestore
from agentdesk.ui.theme import inject_theme

logger = get_logger(__name__)

st.set_page_config(
    page_title="Study Workspace · AgentDesk",
    page_icon="📚",
    layout="wide",
)
inject_theme()

# ── Authentication Check ──────────────────────────────────────────────────────
if not st.session_state.get("user"):
    st.warning("⚠️ Please log in to access the Study Workspace.")
    if st.button("🚀 One-Click Quick Login", type="primary"):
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
if "latest_flashcards" not in st.session_state:
    st.session_state["latest_flashcards"] = None
if "latest_quiz" not in st.session_state:
    st.session_state["latest_quiz"] = None

# Header
st.title("📚 Study Workspace")
st.caption("Upload lectures, PDFs, presentations, audio/video, or spreadsheets (CSV/XLSX) to extract knowledge, study, or analyze data interactively.")

if DEMO_MODE:
    st.info("🧪 **Demo Mode Active** — Fast simulated processing and responses.")

# ── Upload & Options Section ──────────────────────────────────────────────────
st.subheader("1. Ingest Content")
col_upload, col_opts = st.columns([2, 1])

with col_upload:
    uploaded_file = st.file_uploader(
        "Upload file (PDF, PPTX, MP3, WAV, MP4, CSV, XLSX)",
        type=["pdf", "pptx", "mp3", "wav", "m4a", "mp4", "mkv", "webm", "csv", "xlsx"],
        help="Max file size 200 MB",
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

process_btn = st.button("🚀 Process & Ingest Content", type="primary")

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
            quota_mgr = QuotaManager()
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

            # 3. Chunking
            status_text.text("Chunking text with token overlap...")
            progress_bar.progress(55)
            file_id = str(uuid.uuid4())
            chunks = chunk_extracted_documents(extracted_items, source_type, user_id, file_id)

            # 4. Vector Embeddings (BAAI/bge-m3, 1024 dims)
            status_text.text("Generating vector embeddings (BAAI/bge-m3, 1024 dims)...")
            progress_bar.progress(70)
            chunk_texts = [c["content"] for c in chunks]
            embeddings = get_embeddings(chunk_texts)
            for c, emb in zip(chunks, embeddings):
                c["embedding"] = emb

            # 5. Summarization & Study Output Generation
            status_text.text(f"Generating {summary_type} with Qwen2.5-72B-Instruct...")
            progress_bar.progress(85)
            full_text = "\n\n".join(chunk_texts)
            primary_summary = generate_summary(full_text, kind=summary_type, language=language)
            flashcards = generate_summary(full_text, kind="flashcards", language=language)
            quiz = generate_summary(full_text, kind="quiz", language=language)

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
            st.success(f"🎉 Successfully ingested **{file_title}**! Added to your Library.")

        except QuotaExceededError as qe:
            st.error(f"⛔ Quota Limit: {qe}")
        except Exception as exc:
            logger.exception("Processing pipeline error: %s", exc)
            st.error(f"❌ Ingestion Error: {exc}")

# ── Sandboxed Spreadsheet Q&A Section (when active file is a sheet) ───────────
active_df = st.session_state.get("active_df")
if active_df is not None:
    st.divider()
    st.subheader(f"📊 Spreadsheet Analyst: {st.session_state.get('active_file_title', 'Dataset')}")
    st.caption("Ask questions in natural language. The LLM writes Python/pandas code executed in an isolated, secure sandbox.")

    # Table preview expander
    with st.expander(f"👁️ View Dataset Preview ({len(active_df)} rows, {len(active_df.columns)} columns)", expanded=False):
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
        run_sheet_btn = st.button("⚡ Run Data Query", type="primary", key="run_sheet_query")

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
                with st.expander("🛠️ View Sandboxed Python Code"):
                    st.code(qa_res["code"], language="python")
            else:
                st.error(f"Execution Error: {qa_res['error']}")
                with st.expander("🛠️ View Code"):
                    st.code(qa_res["code"], language="python")

# ── Study Outputs Display ─────────────────────────────────────────────────────
if st.session_state.get("latest_summary"):
    st.divider()
    st.subheader(f"📖 Study Outputs: {st.session_state.get('active_file_title', 'Document')}")

    out_tab1, out_tab2, out_tab3, out_tab4 = st.tabs(["📝 Summary & Notes", "🗂️ Flashcards", "❓ Quiz", "📜 Full Text / Transcripts"])

    with out_tab1:
        st.markdown(st.session_state["latest_summary"])

    with out_tab2:
        st.markdown(st.session_state.get("latest_flashcards", "No flashcards generated."))

    with out_tab3:
        st.markdown(st.session_state.get("latest_quiz", "No quiz generated."))

    with out_tab4:
        st.caption("Extracted chunks with source anchors:")
        for c in st.session_state.get("active_chunks", []):
            loc = c.get("metadata", {}).get("location", f"Chunk {c.get('chunk_index')}")
            st.markdown(f"**[{loc}]**")
            st.markdown(f"> {c.get('content')}")

# ── Interactive RAG Chat Section ──────────────────────────────────────────────
st.divider()
st.subheader("💬 Interactive RAG Assistant")
st.caption("Ask questions with citations and verified evidence retrieval.")

for msg in st.session_state["chat_messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("🔍 View Retrieved Sources"):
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

                sources_data = build_sources_expander_data(retrieved, file_title_map)

            st.markdown(answer)
            if sources_data:
                with st.expander("🔍 View Retrieved Sources"):
                    for s in sources_data:
                        st.markdown(f"**[{s['filename']} · {s['location']}]** (Score: `{s['score']}`)")
                        st.caption(s["content"])

            st.session_state["chat_messages"].append({
                "role": "assistant",
                "content": answer,
                "sources": sources_data,
            })
