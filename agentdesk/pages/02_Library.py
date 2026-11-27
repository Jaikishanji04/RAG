"""02_Library.py — Personal Knowledge Library for saved summaries, notes, and media."""
from __future__ import annotations

import pathlib
import sys

import streamlit as st

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from agentdesk.core.config import DEMO_MODE
from agentdesk.core.logging import get_logger
from agentdesk.data.chunks_repo import ChunkRepository
from agentdesk.data.library_repo import LibraryRepository
from agentdesk.library.exporters import (
    create_export_bundle_zip,
    export_docx,
    export_markdown,
    export_pdf,
)
from agentdesk.library.summarizer import generate_summary
from theme import apply_theme

logger = get_logger(__name__)

st.set_page_config(
    page_title="Personal Library · AgentDesk",
    page_icon=":material/inventory_2:",
    layout="wide",
)
apply_theme()

# ── Auth Check ────────────────────────────────────────────────────────────────
if not st.session_state.get("user"):
    st.warning("Please log in to access your Library.", icon=":material/warning:")
    if st.button("One-Click Quick Login", icon=":material/rocket_launch:", type="primary"):
        st.session_state["user"] = {"email": "admin@agentdesk.app", "id": "admin-user"}
        st.session_state["access_token"] = "admin-session"
        st.rerun()
    st.stop()

user = st.session_state["user"]
user_id = user.get("id", "demo-user") if isinstance(user, dict) else getattr(user, "id", "demo-user")
user_jwt = st.session_state.get("access_token")

lib_repo = LibraryRepository(user_jwt)
chunks_repo = ChunkRepository(user_jwt)

# Ensure sample items exist for new users in Demo Mode
if DEMO_MODE:
    existing_items = lib_repo.get_user_items(user_id)
    if not existing_items:
        # Prepopulate demo items
        it1 = lib_repo.create_library_item(
            user_id=user_id,
            title="MIT 6.006: Introduction to Algorithms — Dynamic Programming",
            source_type="youtube",
            source_url="https://www.youtube.com/watch?v=OQ5jsbhAv_M",
            duration="52 min",
            language="English",
            tags=["algorithms", "cs", "mit"],
        )
        lib_repo.add_summary(it1["id"], user_id, "short", "Covers memoization, subproblem graphs, and bottom-up Fibonacci and shortest path algorithms.")
        lib_repo.add_summary(it1["id"], user_id, "detailed", "### Dynamic Programming Notes\n\n1. **Memoization vs Tabulation**: Memoization caches top-down recursive calls.\n2. **DAG Formulation**: Every DP problem corresponds to a DAG of subproblems.\n3. **Five Steps of DP**: Define subproblems, guess choices, relate subproblem solutions, recurse & memoize, solve original problem.")
        lib_repo.add_summary(it1["id"], user_id, "key_points", "- DP = recursion + memoization.\n- Subproblem graph must be acyclic (DAG).\n- Time = #subproblems × time/subproblem.")
        lib_repo.add_summary(it1["id"], user_id, "flashcards", "**Q**: What is the fundamental property of subproblems in DP?\n**A**: Overlapping subproblems and optimal substructure.\n---\n**Q**: What is the runtime of top-down memoized Fibonacci?\n**A**: O(n) instead of O(2^n).")
        lib_repo.add_summary(it1["id"], user_id, "quiz", "1. What does DP eliminate?\nA) Subproblems\nB) Redundant computation (Correct)\nC) Base cases\nD) Recursion trees")

        it2 = lib_repo.create_library_item(
            user_id=user_id,
            title="Deep Learning Foundations & Attention Mechanism",
            source_type="pdf",
            page_count=28,
            language="English",
            tags=["ml", "transformers", "research"],
        )
        lib_repo.add_summary(it2["id"], user_id, "short", "Analysis of Transformer architecture, Scaled Dot-Product Attention, and Multi-Head Attention mechanisms.")
        lib_repo.add_summary(it2["id"], user_id, "detailed", "### Attention Is All You Need\n\n- Replaces recurrence with self-attention.\n- Scaled Dot-Product formula: softmax(QK^T / sqrt(d_k))V.\n- Enables full parallelization during training.")

        it3 = lib_repo.create_library_item(
            user_id=user_id,
            title="Quarterly Sales & Revenue Analysis (Q3)",
            source_type="sheet",
            page_count=1450,
            language="English",
            tags=["finance", "sales", "analytics"],
        )
        lib_repo.add_summary(it3["id"], user_id, "short", "Spreadsheet tracking 1,450 transactions across 4 regions with 18% YoY growth.")

# Session state for detail view
if "selected_item_id" not in st.session_state:
    st.session_state["selected_item_id"] = None

# Header
st.title(":material/inventory_2: Personal Library")
st.caption("Browse, search, export, and study your saved summaries and knowledge bases.")

# ── Item Detail View Modal / Panel ────────────────────────────────────────────
selected_item_id = st.session_state.get("selected_item_id")
if selected_item_id:
    item = lib_repo.get_item_details(selected_item_id, user_id)
    if not item:
        st.session_state["selected_item_id"] = None
        st.rerun()

    # Back button
    if st.button("Back to Library Grid", icon=":material/arrow_back:"):
        st.session_state["selected_item_id"] = None
        st.rerun()

    st.markdown("---")
    header_col1, header_col2 = st.columns([3, 1])

    with header_col1:
        st.subheader(f":material/menu_book: {item.get('title')}")
        meta_str = f"**Type:** {item.get('source_type', '').title()} | **Language:** {item.get('language', 'English')}"
        if item.get("duration"):
            meta_str += f" | **Duration:** {item['duration']}"
        if item.get("page_count"):
            meta_str += f" | **Pages / Rows:** {item['page_count']}"
        st.markdown(meta_str)

        # Tags display
        tag_html = " ".join(f'<span class="agd-chip">#{t}</span>' for t in item.get("tags", []))
        st.markdown(tag_html, unsafe_allow_html=True)

    with header_col2:
        # Original file status
        file_id = item.get("file_id")
        if file_id:
            st.info("Original file removed (storage policy). Knowledge preserved.", icon=":material/save:")
        else:
            st.info("Cloud knowledge entry", icon=":material/cloud:")

        fav_label = "Favorited" if item.get("favorite") else "Add to Favorites"
        fav_icon = ":material/star:" if item.get("favorite") else ":material/star_border:"
        if st.button(fav_label, icon=fav_icon, key="detail_fav_btn"):
            lib_repo.update_item(item["id"], user_id, favorite=not item.get("favorite"))
            st.rerun()

    # Action Toolbar
    act_col1, act_col2, act_col3, act_col4 = st.columns(4)
    with act_col1:
        if st.button("Study & Chat with this item", icon=":material/chat:"):
            st.session_state["active_file_id"] = item.get("file_id") or item["id"]
            st.session_state["active_file_title"] = item["title"]
            # Load primary summary into workspace
            summaries_dict = {s.get("kind"): s.get("content") for s in item.get("summaries", [])}
            st.session_state["latest_summary"] = summaries_dict.get("detailed") or summaries_dict.get("short")
            st.session_state["latest_flashcards"] = summaries_dict.get("flashcards")
            st.session_state["latest_quiz"] = summaries_dict.get("quiz")
            st.switch_page("pages/01_Study_Workspace.py")

    with act_col2, st.popover("Rename / Move", icon=":material/edit:"):
        new_title = st.text_input("Title", value=item.get("title", ""))
        new_tag = st.text_input("Add Tag", placeholder="e.g. physics")
        if st.button("Save Changes"):
            lib_repo.update_item(item["id"], user_id, title=new_title)
            if new_tag:
                lib_repo.add_tag(item["id"], user_id, new_tag)
            st.success("Updated!", icon=":material/check_circle:")
            st.rerun()

    with act_col3:
        with st.popover("Regenerate", icon=":material/refresh:"):
            regen_kind = st.selectbox("Output Kind", ["Detailed Notes", "Short Summary", "Key Points", "Glossary", "Flashcards", "Quiz", "Timeline"])
            regen_lang = st.selectbox("Language", ["English", "Hindi", "Spanish", "French", "German"])
            if st.button("Regenerate Output"):
                with st.spinner("Generating fresh output with Qwen2.5..."):
                    # Use existing summary content as base
                    base_text = "\n\n".join(s.get("content", "") for s in item.get("summaries", [])) or item["title"]
                    new_content = generate_summary(base_text, kind=regen_kind, language=regen_lang)
                    lib_repo.add_summary(item["id"], user_id, regen_kind.lower().replace(" ", "_"), new_content)
                st.success("Regenerated successfully!", icon=":material/check_circle:")
                st.rerun()

    with act_col4:
        with st.popover("Delete Item", icon=":material/delete:"):
            st.warning("This will permanently remove this entry, its summaries, and vector embeddings.", icon=":material/warning:")
            if st.button("Confirm Delete", type="primary"):
                lib_repo.delete_item(item["id"], user_id)
                st.session_state["selected_item_id"] = None
                st.success("Deleted from Library.", icon=":material/check_circle:")
                st.rerun()

    # Detail View Tabs
    summaries_map = {s.get("kind", "").lower(): s.get("content", "") for s in item.get("summaries", [])}

    tab_sum, tab_det, tab_pts, tab_fc, tab_qz, tab_tr, tab_exp = st.tabs([
        ":material/summarize: Summary",
        ":material/description: Detailed Notes",
        ":material/lightbulb: Key Points",
        ":material/style: Flashcards",
        ":material/help: Quiz",
        ":material/menu_book: Transcript / Content",
        ":material/download: Export",
    ])

    with tab_sum:
        st.markdown(summaries_map.get("short") or summaries_map.get("detailed") or "No summary available.")

    with tab_det:
        st.markdown(summaries_map.get("detailed") or "Detailed notes not yet generated. Click **Regenerate** above.")

    with tab_pts:
        st.markdown(summaries_map.get("key_points") or "Key points not generated. Click **Regenerate** above.")

    with tab_fc:
        st.markdown(summaries_map.get("flashcards") or "No flashcards generated.")

    with tab_qz:
        st.markdown(summaries_map.get("quiz") or "No quiz generated.")

    with tab_tr:
        # Load transcript or chunks if available
        if item.get("file_id"):
            chunks = chunks_repo.get_chunks_by_file(item["file_id"], user_id)
            if chunks:
                for c in chunks:
                    loc = c.get("metadata", {}).get("location", f"Chunk {c.get('chunk_index')}")
                    st.markdown(f"**[{loc}]** {c.get('content')}")
            else:
                st.caption("Extracted text stored in vector knowledge base.")
        else:
            st.caption("No raw transcript chunks linked.")

    with tab_exp:
        st.subheader("Export Study Documents")
        st.caption("Download formatted study materials for offline study and printing.")

        title = item.get("title", "Study_Notes")
        safe_name = "".join(c if c.isalnum() or c in "._- " else "_" for c in title).strip()[:40]

        md_data = export_markdown(title, summaries_map, item)
        docx_data = export_docx(title, summaries_map, item)
        pdf_data = export_pdf(title, summaries_map, item)

        col_md, col_docx, col_pdf = st.columns(3)
        col_md.download_button(
            "Download Markdown (.md)",
            data=md_data,
            file_name=f"{safe_name}.md",
            mime="text/markdown",
            icon=":material/description:",
        )
        col_docx.download_button(
            "Download Word (.docx)",
            data=docx_data,
            file_name=f"{safe_name}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            icon=":material/article:",
        )
        col_pdf.download_button(
            "Download PDF (.pdf)",
            data=pdf_data,
            file_name=f"{safe_name}.pdf",
            mime="application/pdf",
            icon=":material/picture_as_pdf:",
        )

    st.stop()

# ── Library Grid View ─────────────────────────────────────────────────────────

# Search & Filter Bar
f_col1, f_col2, f_col3, f_col4 = st.columns([2, 1, 1, 1])

with f_col1:
    search_query = st.text_input("Search titles, summaries, and tags...", placeholder="Type to search...", key="lib_search_input")
with f_col2:
    sort_by = st.selectbox("Sort by", ["Newest", "Oldest", "Title", "Duration / Pages"])
with f_col3:
    fav_only = st.checkbox("Favorites only", value=False)
with f_col4:
    page_size = st.selectbox("Items per page", [6, 9, 12, 24], index=1)

# Tab Categories
tab_all, tab_video, tab_pdf, tab_sheets = st.tabs([
    ":material/public: All Items",
    ":material/videocam: Videos & Audio",
    ":material/description: PDFs & Documents",
    ":material/table_chart: Spreadsheets",
])

sort_key_map = {
    "Newest": "newest",
    "Oldest": "oldest",
    "Title": "title",
    "Duration / Pages": "duration_pages",
}


def render_grid(source_filter: str | None = None, grid_key: str = "all"):
    items = lib_repo.get_user_items(
        user_id=user_id,
        source_type=source_filter,
        search_query=search_query,
        favorite_only=fav_only,
        sort_by=sort_key_map.get(sort_by, "newest"),
    )

    if not items:
        st.markdown(
            """
            <div style="text-align: center; padding: 3rem 1rem;">
                <div class="icon-chip" style="margin: 0 auto 1rem auto; width: 64px; height: 64px; border-radius: 16px;"><span class="mi" style="font-size: 36px;">inventory_2</span></div>
                <h3>Your Library is empty</h3>
                <p class="agd-muted">Upload lectures, PDFs, presentations or spreadsheets in the Study Workspace.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Upload your first file", icon=":material/upload:", type="primary", key=f"upload_first_{grid_key}"):
            st.switch_page("pages/01_Study_Workspace.py")
        return

    # "Download All Selected / Filtered" bundle
    bundle_col1, bundle_col2 = st.columns([3, 1])
    with bundle_col1:
        st.caption(f"Showing **{len(items)}** saved items")
    with bundle_col2:
        zip_bundle = create_export_bundle_zip(items)
        st.download_button(
            "Download All as ZIP",
            data=zip_bundle,
            file_name="AgentDesk_Library_Bundle.zip",
            mime="application/zip",
            icon=":material/folder_zip:",
            help="Download all items in Markdown, Word, and PDF formats.",
            key=f"dl_bundle_{grid_key}",
        )

    # 3-column Card Grid
    cols = st.columns(3)
    for idx, it in enumerate(items):
        with cols[idx % 3]:
            # Type icon
            stype = it.get("source_type", "doc").lower()
            icon_name = "videocam" if stype in ["video", "youtube"] else "headphones" if stype == "audio" else "description" if stype == "pdf" else "table_chart" if stype == "sheet" else "article"
            fav_icon_name = "star" if it.get("favorite") else "star_border"
            fav_color = "#C2410C" if it.get("favorite") else "#78716C"

            # 2-line summary preview
            summaries = it.get("summaries", [])
            preview_text = ""
            if summaries:
                preview_text = summaries[0].get("content", "").replace("#", "").strip()[:140] + "..."
            else:
                preview_text = "No summary generated yet."

            tag_html = " ".join(f'<span class="agd-chip">#{t}</span>' for t in it.get("tags", []))
            meta_info = f"{it.get('duration') or (str(it.get('page_count')) + ' pages' if it.get('page_count') else '') or it.get('language', '')}"

            st.markdown(
                f"""
                <div class="card" style="min-height: 220px; display: flex; flex-direction: column; justify-content: space-between;">
                    <div>
                        <div style="display: flex; justify-content: space-between; align-items: center;">
                            <span class="mi" style="font-size: 1.6rem; color: #C2410C;">{icon_name}</span>
                            <span class="mi" style="font-size: 1.2rem; color: {fav_color};">{fav_icon_name}</span>
                        </div>
                        <h4 style="margin: 0.4rem 0 0.2rem 0; font-size: 1.05rem; line-height: 1.3; color: #292524;">{it.get('title', 'Document')}</h4>
                        <div class="app-sub" style="font-size: 0.85rem; margin-bottom: 0.4rem;">{it.get('source_type', '').title()} · {meta_info}</div>
                        <div style="margin-bottom: 0.5rem;">{tag_html}</div>
                        <p style="font-size: 0.85rem; color: #78716C; margin-top: 0.4rem;">{preview_text}</p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            btn_col1, btn_col2 = st.columns([2, 1])
            with btn_col1:
                if st.button("Open Item", icon=":material/open_in_new:", key=f"open_{grid_key}_{it['id']}"):
                    st.session_state["selected_item_id"] = it["id"]
                    st.rerun()
            with btn_col2:
                fav_btn_icon = ":material/star:" if it.get("favorite") else ":material/star_border:"
                if st.button("Fav" if it.get("favorite") else "Star", icon=fav_btn_icon, key=f"fav_{grid_key}_{it['id']}"):
                    lib_repo.update_item(it["id"], user_id, favorite=not it.get("favorite"))
                    st.rerun()


with tab_all:
    render_grid(None, grid_key="all")

with tab_video:
    render_grid("video_audio", grid_key="video")

with tab_pdf:
    render_grid("pdf_docs", grid_key="pdf")

with tab_sheets:
    render_grid("sheets", grid_key="sheets")
