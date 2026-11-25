"""Hybrid Retriever with BAAI/bge-reranker-v2-m3 and strict user_id isolation."""
from __future__ import annotations

import math
import time
from typing import Any

from agentdesk.core.config import (
    DEMO_MODE,
    HF_API_TOKEN,
    get_inference_config,
    get_model_config,
)
from agentdesk.core.logging import get_logger
from agentdesk.rag.embeddings import get_single_embedding

logger = get_logger(__name__)


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Compute cosine similarity between two float vectors."""
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1)) or 1e-9
    norm2 = math.sqrt(sum(b * b for b in v2)) or 1e-9
    return dot / (norm1 * norm2)


class HybridRetriever:
    """Retrieves relevant chunks filtered by user_id and optionally file_ids, then reranks."""

    def __init__(self, user_id: str, supabase_client=None) -> None:
        self.user_id = user_id
        self.client = supabase_client

    def retrieve(
        self,
        query: str,
        file_ids: list[str] | None = None,
        top_k: int = 5,
        local_chunks: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve top_k chunks for query, strictly isolating by self.user_id."""
        query_emb = get_single_embedding(query)
        candidates: list[dict[str, Any]] = []

        # 1. If local_chunks provided (e.g. in-memory or demo mode)
        if local_chunks:
            for c in local_chunks:
                # Security isolation
                if c.get("user_id") != self.user_id:
                    continue
                if file_ids and c.get("file_id") not in file_ids:
                    continue
                c_emb = c.get("embedding")
                sim = cosine_similarity(query_emb, c_emb) if c_emb else 0.5
                candidates.append({**c, "similarity": sim})
            candidates.sort(key=lambda x: x.get("similarity", 0), reverse=True)
            candidates = candidates[: top_k * 3]

        # 2. Or query Supabase match_chunks RPC function
        elif self.client:
            try:
                rpc_params = {
                    "query_embedding": query_emb,
                    "match_count": top_k * 3,
                    "filter_user_id": self.user_id,
                }
                if file_ids:
                    rpc_params["filter_file_ids"] = file_ids

                res = self.client.rpc("match_chunks", rpc_params).execute()
                candidates = res.data or []
            except Exception as exc:
                logger.warning("Supabase match_chunks RPC failed: %s", exc)

        if not candidates:
            return []

        # 3. Rerank using BAAI/bge-reranker-v2-m3
        reranked = self.rerank(query, candidates, top_k=top_k)
        return reranked

    def rerank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Rerank candidates using HF Inference BAAI/bge-reranker-v2-m3."""
        if not candidates:
            return []

        cfg = get_model_config()
        reranker_model = cfg.get("reranker", {}).get("model", "BAAI/bge-reranker-v2-m3")

        if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
            return candidates[:top_k]

        from huggingface_hub import InferenceClient

        inf_cfg = get_inference_config()
        retries = inf_cfg.get("max_retries", 2)
        timeout = inf_cfg.get("timeout_seconds", 30)

        client = InferenceClient(token=HF_API_TOKEN, timeout=timeout)

        # Build pair inputs
        pairs = [[query, c.get("content", "")] for c in candidates]

        for attempt in range(retries):
            try:
                # Call ranking / sentence similarity
                scores = client.sentence_similarity(
                    sentence=query,
                    other_sentences=[c.get("content", "") for c in candidates],
                    model=reranker_model,
                )
                if isinstance(scores, list) and len(scores) == len(candidates):
                    for idx, s in enumerate(scores):
                        candidates[idx]["rerank_score"] = float(s)
                    candidates.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)
                    return candidates[:top_k]
                break
            except Exception as exc:
                logger.warning("Reranker call failed (attempt %d): %s", attempt + 1, exc)
                time.sleep(1.0)

        # Fallback to vector similarity ordering
        return candidates[:top_k]
