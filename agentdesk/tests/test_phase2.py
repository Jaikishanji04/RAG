"""Comprehensive tests for Phase 2: Ingestion, Chunking, Embeddings, RAG, and Quotas."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ["DEMO_MODE"] = "true"
os.environ.setdefault("HF_API_TOKEN", "hf_test_token")
os.environ.setdefault("FERNET_KEY", "IxJc9WMVcClN5OtEX0IB-EPM-8hBRwOO6pWbauWlqew=")

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agentdesk.core.quotas import QuotaExceededError, QuotaManager
from agentdesk.ingest.chunking import chunk_extracted_documents, chunk_text
from agentdesk.ingest.tabular import extract_tabular_data
from agentdesk.library.summarizer import generate_summary
from agentdesk.rag.citations import format_citation
from agentdesk.rag.embeddings import get_embeddings, get_single_embedding
from agentdesk.rag.retriever import HybridRetriever, cosine_similarity


# ── Ingestion & Chunking Tests ────────────────────────────────────────────────
def test_chunk_text_basic():
    text = "word " * 1200
    chunks = chunk_text(text, chunk_size=500, chunk_overlap=50)
    assert len(chunks) >= 2
    assert chunks[0]["chunk_index"] == 0
    assert chunks[1]["chunk_index"] == 1


def test_chunk_extracted_documents_with_metadata():
    extracted = [
        {"page": 1, "text": "Page one text discussing biology and cell division."},
        {"page": 2, "text": "Page two text explaining mitochondria and ATP production."},
    ]
    chunks = chunk_extracted_documents(extracted, "pdf", user_id="user-123", file_id="file-abc")
    assert len(chunks) == 2
    assert chunks[0]["metadata"]["page"] == 1
    assert chunks[0]["metadata"]["location"] == "Page 1"
    assert chunks[1]["metadata"]["page"] == 2
    assert chunks[1]["user_id"] == "user-123"


def test_tabular_extraction_csv():
    csv_bytes = b"Student,Score,Grade\nAlice,95,A\nBob,82,B\nCharlie,78,C\n"
    res = extract_tabular_data(csv_bytes, "grades.csv")
    assert res["row_count"] == 3
    assert res["col_count"] == 3
    assert "Alice" in res["text_summary"]


# ── Embeddings & Vector Math Tests ────────────────────────────────────────────
def test_embeddings_dimensions():
    texts = ["First test sentence", "Second test sentence about machine learning"]
    embeddings = get_embeddings(texts)
    assert len(embeddings) == 2
    assert len(embeddings[0]) == 1024
    assert len(embeddings[1]) == 1024


def test_cosine_similarity():
    v1 = [1.0, 0.0, 0.0]
    v2 = [1.0, 0.0, 0.0]
    v3 = [0.0, 1.0, 0.0]
    assert pytest.approx(cosine_similarity(v1, v2)) == 1.0
    assert pytest.approx(cosine_similarity(v1, v3)) == 0.0


# ── Strict Tenant Isolation Test ──────────────────────────────────────────────
def test_retriever_strict_tenant_isolation():
    """Verify that User A can NEVER retrieve chunks belonging to User B."""
    retriever_user_a = HybridRetriever(user_id="user-A")

    local_chunks = [
        {
            "id": "c-1",
            "user_id": "user-A",
            "file_id": "f-1",
            "content": "Secret notes belonging only to User A.",
            "embedding": get_single_embedding("Secret notes belonging only to User A."),
        },
        {
            "id": "c-2",
            "user_id": "user-B",
            "file_id": "f-2",
            "content": "Confidential medical records belonging only to User B.",
            "embedding": get_single_embedding("Confidential medical records belonging only to User B."),
        },
    ]

    # User A searches for User B's content
    results = retriever_user_a.retrieve(
        query="Confidential medical records",
        local_chunks=local_chunks,
    )

    # Must ONLY return user A's chunk, NEVER user B's chunk
    returned_user_ids = {r["user_id"] for r in results}
    assert "user-B" not in returned_user_ids
    for r in results:
        assert r["user_id"] == "user-A"


# ── Citations Tests ───────────────────────────────────────────────────────────
def test_citations_formatting():
    chunk = {
        "file_id": "f-100",
        "metadata": {"filename": "CS101.pdf", "location": "Page 14"},
        "content": "A tree is a connected acyclic undirected graph.",
    }
    citation = format_citation(chunk)
    assert citation == "[CS101.pdf · Page 14]"


# ── Summarizer Tests ──────────────────────────────────────────────────────────
def test_summarizer_outputs():
    text = "Artificial intelligence is the intelligence of machines or software."
    summary = generate_summary(text, kind="short", language="English")
    assert isinstance(summary, str)
    assert len(summary) > 10


# ── Quotas Tests ──────────────────────────────────────────────────────────────
def test_quota_limits():
    mgr = QuotaManager({"max_file_size_mb": 10, "max_storage_mb": 20, "max_files": 5})

    # Within limits
    mgr.validate_upload(file_size_bytes=5 * 1024 * 1024, current_user_storage_bytes=0, current_user_file_count=0)

    # Exceeds max file size
    with pytest.raises(QuotaExceededError, match="exceeds maximum allowed limit"):
        mgr.validate_upload(file_size_bytes=15 * 1024 * 1024)

    # Exceeds total storage
    with pytest.raises(QuotaExceededError, match="exceed your total storage quota"):
        mgr.validate_upload(file_size_bytes=8 * 1024 * 1024, current_user_storage_bytes=15 * 1024 * 1024)

    # Exceeds max file count
    with pytest.raises(QuotaExceededError, match="maximum allowed limit of 5 files"):
        mgr.validate_upload(file_size_bytes=1024, current_user_file_count=5)
