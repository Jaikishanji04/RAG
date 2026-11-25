"""Comprehensive tests for Phase 3: Library, Exporters, Tagging, and Search/Filters."""
from __future__ import annotations

import io
import os
import sys
import zipfile
from pathlib import Path

os.environ["DEMO_MODE"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agentdesk.data.library_repo import LibraryRepository
from agentdesk.library.exporters import (
    create_export_bundle_zip,
    export_docx,
    export_markdown,
    export_pdf,
)
from agentdesk.library.tagging import suggest_tags


# ── Tagging Tests ─────────────────────────────────────────────────────────────
def test_suggest_tags():
    title = "Machine Learning and Neural Network Fundamentals"
    content = "Supervised learning algorithms and backpropagation in deep networks."
    tags = suggest_tags(title, content, max_tags=4)
    assert len(tags) > 0
    assert any(t in ["machine", "learning", "neural", "network", "algorithms"] for t in tags)


# ── Exporter Tests ────────────────────────────────────────────────────────────
def test_export_markdown():
    summaries = {
        "short": "Short summary text.",
        "detailed": "Detailed notes on quantum computing.",
    }
    md_bytes = export_markdown("Quantum Physics", summaries, {"source_type": "pdf", "language": "English"})
    text = md_bytes.decode("utf-8")
    assert "# Quantum Physics" in text
    assert "Short summary text." in text
    assert "Detailed notes on quantum computing." in text


def test_export_docx():
    summaries = {"detailed": "Comprehensive study notes."}
    docx_bytes = export_docx("Biology 101", summaries, {"source_type": "pdf"})
    assert len(docx_bytes) > 100
    # Check DOCX file signature (ZIP container PK\x03\x04)
    assert docx_bytes[:4] == b"PK\x03\x04"


def test_export_pdf():
    summaries = {"detailed": "Key principles of microeconomics."}
    pdf_bytes = export_pdf("Economics", summaries, {"source_type": "pdf"})
    assert len(pdf_bytes) > 100
    assert pdf_bytes[:4] == b"%PDF"


def test_export_bundle_zip():
    items = [
        {
            "title": "Algorithms Lecture",
            "source_type": "video",
            "summaries": [{"kind": "short", "content": "Algorithms summary."}],
        }
    ]
    zip_bytes = create_export_bundle_zip(items)
    assert len(zip_bytes) > 200
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        assert any(n.endswith(".md") for n in names)
        assert any(n.endswith(".docx") for n in names)
        assert any(n.endswith(".pdf") for n in names)


# ── Library Repository & Filter Tests ─────────────────────────────────────────
def test_library_crud_and_tenant_isolation():
    repo = LibraryRepository()

    # User A creates items
    item_a = repo.create_library_item(
        user_id="user_alpha",
        title="Cellular Respiration in Biology",
        source_type="pdf",
        page_count=15,
        tags=["biology", "cells"],
    )
    repo.add_summary(item_a["id"], "user_alpha", "short", "Overview of glycolysis and Krebs cycle.")

    # User B creates items
    item_b = repo.create_library_item(
        user_id="user_beta",
        title="Microeconomic Theory & Monopolies",
        source_type="video",
        duration="45 min",
        tags=["economics"],
    )
    repo.add_summary(item_b["id"], "user_beta", "short", "Monopolistic competition and deadweight loss.")

    # User Alpha MUST NOT see User Beta's item
    alpha_items = repo.get_user_items("user_alpha")
    alpha_titles = [i["title"] for i in alpha_items]
    assert "Cellular Respiration in Biology" in alpha_titles
    assert "Microeconomic Theory & Monopolies" not in alpha_titles

    # User Beta MUST NOT see User Alpha's item
    beta_items = repo.get_user_items("user_beta")
    beta_titles = [i["title"] for i in beta_items]
    assert "Microeconomic Theory & Monopolies" in beta_titles
    assert "Cellular Respiration in Biology" not in beta_titles

    # Test Search
    search_res = repo.get_user_items("user_alpha", search_query="glycolysis")
    assert len(search_res) == 1
    assert search_res[0]["id"] == item_a["id"]

    # Test Favorites
    repo.update_item(item_a["id"], "user_alpha", favorite=True)
    fav_res = repo.get_user_items("user_alpha", favorite_only=True)
    assert len(fav_res) == 1

    # Test Source Type Filter
    video_res = repo.get_user_items("user_alpha", source_type="video_audio")
    assert len(video_res) == 0  # item_a is pdf
    pdf_res = repo.get_user_items("user_alpha", source_type="pdf_docs")
    assert len(pdf_res) == 1

    # Test Cascade Delete
    repo.delete_item(item_a["id"], "user_alpha")
    after_del = repo.get_user_items("user_alpha")
    assert not any(i["id"] == item_a["id"] for i in after_del)
