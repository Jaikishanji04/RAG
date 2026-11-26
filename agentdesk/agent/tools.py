"""
agentdesk.agent.tools
=====================
Tool registry for the AgentDesk orchestrator.

Each tool is a plain Python callable that the orchestrator can dispatch
by name.  Tools return JSON-serialisable dicts so they can be injected
directly back into the LLM context as tool-result messages.

Demo-mode stubs are provided for every tool so the system works offline
when DEMO_MODE=true.
"""
from __future__ import annotations

import json
import traceback
from typing import Any, Callable

import agentdesk.core.config as _cfg
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Type alias
# ---------------------------------------------------------------------------
ToolResult = dict[str, Any]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _demo_mode() -> bool:
    return _cfg.DEMO_MODE


# ---------------------------------------------------------------------------
# 1. search_documents
# ---------------------------------------------------------------------------


def search_documents(
    query: str,
    user_id: str,
    file_ids: list[str] | None = None,
    top_k: int = 5,
) -> ToolResult:
    """Hybrid BM25 + vector search over the user's uploaded documents."""
    if _demo_mode():
        return {
            "chunks": [
                {
                    "text": (
                        "Mitochondria are membrane-bound organelles found in "
                        "eukaryotic cells.  They generate most of the cell's "
                        "supply of ATP via oxidative phosphorylation."
                    ),
                    "source": "Biology_Notes.pdf",
                    "page": 3,
                    "score": 0.92,
                },
                {
                    "text": (
                        "The inner mitochondrial membrane contains the electron "
                        "transport chain and ATP synthase."
                    ),
                    "source": "Biology_Notes.pdf",
                    "page": 4,
                    "score": 0.87,
                },
            ],
            "total": 2,
        }

    try:
        from agentdesk.data.chunks_repo import ChunkRepository
        from agentdesk.data.library_repo import LibraryRepository
        from agentdesk.rag.retriever import HybridRetriever

        chunks_repo = ChunkRepository()
        local_chunks = chunks_repo.get_all_chunks_for_user(user_id)

        # Also include library summaries as searchable fallback chunks if available
        lib_items = LibraryRepository().get_user_items(user_id=user_id)
        for item in lib_items:
            for s in item.get("summaries", []):
                content = s.get("content", "")
                if content:
                    local_chunks.append({
                        "user_id": user_id,
                        "file_id": item.get("file_id") or item.get("id"),
                        "content": content,
                        "metadata": {"source": item.get("title", "Library Item"), "page": 1},
                    })

        if not local_chunks:
            return {"chunks": [], "total": 0, "message": "No uploaded lectures or documents found yet."}

        retriever = HybridRetriever(user_id=user_id)
        chunks = retriever.retrieve(query, file_ids=file_ids, top_k=top_k, local_chunks=local_chunks)
        return {
            "chunks": [
                {
                    "text": c.get("content") or c.get("text", ""),
                    "source": (c.get("metadata") or {}).get("source", c.get("source", "Document")),
                    "page": (c.get("metadata") or {}).get("page", 1),
                    "score": round(float(c.get("similarity") or c.get("score") or 0), 4),
                }
                for c in chunks
            ],
            "total": len(chunks),
        }
    except Exception as exc:
        logger.error("search_documents failed: %s", exc)
        return {"error": str(exc), "chunks": [], "total": 0}


# ---------------------------------------------------------------------------
# 2. query_spreadsheet
# ---------------------------------------------------------------------------


def query_spreadsheet(
    question: str,
    file_key: str,
    user_id: str,
) -> ToolResult:
    """Answer a natural-language question about a CSV / Excel file."""
    if _demo_mode():
        return {
            "answer": (
                "The total revenue for Q3 was $127,450, which represents a "
                "12% increase compared to Q2."
            ),
            "code": "result = df.groupby('quarter')['revenue'].sum()['Q3']",
            "chart_path": None,
        }

    try:
        from agentdesk.agent.table_qa import TableQA

        qa = TableQA()
        result = qa.answer(question=question, file_key=file_key, user_id=user_id)
        return result
    except Exception as exc:
        logger.error("query_spreadsheet failed: %s", exc)
        return {"error": str(exc), "answer": "", "code": "", "chart_path": None}


# ---------------------------------------------------------------------------
# 3. search_inbox
# ---------------------------------------------------------------------------


def search_inbox(
    nl_query: str,
    user_id: str,
    max_results: int = 10,
) -> ToolResult:
    """Search the user's email inbox with a natural-language query."""
    if _demo_mode():
        return {
            "messages": [
                {
                    "id": "mock-001",
                    "subject": "Assignment 3 deadline extended",
                    "sender": "prof.smith@university.edu",
                    "date": "2024-11-20",
                    "snippet": "The deadline for Assignment 3 has been extended to 1 December.",
                },
                {
                    "id": "mock-002",
                    "subject": "Study group meeting this Friday",
                    "sender": "alice@student.edu",
                    "date": "2024-11-19",
                    "snippet": "Can we meet at 3 PM in the library?",
                },
            ],
            "total": 2,
        }

    try:
        from agentdesk.mail.mock_provider import MockMailProvider
        from agentdesk.mail.filter_translator import translate_nl_to_filter

        provider = MockMailProvider()  # TODO: swap for GmailProvider when OAuth ready
        mail_filter = translate_nl_to_filter(nl_query)
        messages = provider.search(mail_filter, max_results=max_results)
        return {
            "messages": [
                {
                    "id": m.id,
                    "subject": m.subject,
                    "sender": m.sender,
                    "date": str(m.date),
                    "snippet": m.body[:200],
                }
                for m in messages
            ],
            "total": len(messages),
        }
    except Exception as exc:
        logger.error("search_inbox failed: %s", exc)
        return {"error": str(exc), "messages": [], "total": 0}


# ---------------------------------------------------------------------------
# 4. extract_deadlines
# ---------------------------------------------------------------------------


def extract_deadlines(
    user_id: str,
    max_messages: int = 20,
) -> ToolResult:
    """Scan the inbox and extract upcoming deadlines."""
    if _demo_mode():
        return {
            "deadlines": [
                {
                    "title": "Assignment 3 submission",
                    "due": "2024-12-01T23:59:00",
                    "source": "prof.smith@university.edu",
                    "confidence": 0.95,
                },
                {
                    "title": "Group project milestone",
                    "due": "2024-11-28T17:00:00",
                    "source": "alice@student.edu",
                    "confidence": 0.80,
                },
            ],
            "total": 2,
        }

    try:
        from agentdesk.mail.mock_provider import MockMailProvider
        from agentdesk.calendar_sync.extractor import scan_and_extract_deadlines

        provider = MockMailProvider()
        deadlines = scan_and_extract_deadlines(
            provider, user_id=user_id, max_messages=max_messages
        )
        return {
            "deadlines": [
                {
                    "title": d.title,
                    "due": d.due_datetime.isoformat() if d.due_datetime else None,
                    "source": d.source_mail_sender,
                    "confidence": round(float(d.confidence or 0), 2),
                }
                for d in deadlines
            ],
            "total": len(deadlines),
        }
    except Exception as exc:
        logger.error("extract_deadlines failed: %s", exc)
        return {"error": str(exc), "deadlines": [], "total": 0}


# ---------------------------------------------------------------------------
# 5. generate_summary
# ---------------------------------------------------------------------------

_ALLOWED_KINDS = {
    "outline", "bullets", "flashcards", "qa_pairs",
    "timeline", "abstract", "teach_me",
}


def generate_summary(
    text: str,
    kind: str = "bullets",
    language: str = "English",
    user_id: str = "demo",
) -> ToolResult:
    """Summarise a long text in a chosen style."""
    if kind not in _ALLOWED_KINDS:
        return {"error": f"Unknown kind '{kind}'. Choose from: {', '.join(sorted(_ALLOWED_KINDS))}"}

    if _demo_mode():
        return {
            "summary": (
                f"**Demo {kind} summary** (language: {language})\n\n"
                "• Key point 1: This is an example bullet summarising the content.\n"
                "• Key point 2: Another important concept from the material.\n"
                "• Key point 3: Final takeaway for revision."
            ),
            "kind": kind,
            "language": language,
        }

    try:
        from agentdesk.library.summarizer import Summarizer

        summarizer = Summarizer()
        summary = summarizer.summarise(text=text, kind=kind, language=language)
        return {"summary": summary, "kind": kind, "language": language}
    except Exception as exc:
        logger.error("generate_summary failed: %s", exc)
        return {"error": str(exc), "summary": ""}


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, Callable] = {
    "search_documents": search_documents,
    "query_spreadsheet": query_spreadsheet,
    "search_inbox": search_inbox,
    "extract_deadlines": extract_deadlines,
    "generate_summary": generate_summary,
}


def dispatch_tool(name: str, params: dict, user_id: str) -> ToolResult:
    """
    Look up *name* in the registry and call it with *params* + *user_id*.

    Returns a dict with either the tool's result or an ``"error"`` key.
    """
    if name not in TOOL_REGISTRY:
        return {"error": f"Unknown tool '{name}'. Available: {list(TOOL_REGISTRY)}"}

    fn = TOOL_REGISTRY[name]
    # Inject user_id into params (every tool accepts it)
    merged = {**params, "user_id": user_id}

    # Strip keys the specific function doesn't accept
    import inspect
    sig = inspect.signature(fn)
    valid_keys = set(sig.parameters)
    filtered = {k: v for k, v in merged.items() if k in valid_keys}

    try:
        result = fn(**filtered)
    except Exception as exc:
        logger.error("Tool %s raised: %s\n%s", name, exc, traceback.format_exc())
        result = {"error": str(exc)}

    return result
