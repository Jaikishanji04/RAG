"""Embedding generation using Hugging Face InferenceClient (BAAI/bge-m3, 1024 dims)."""
from __future__ import annotations

import hashlib
import math
import time

from agentdesk.core.config import (
    DEMO_MODE,
    HF_API_TOKEN,
    get_inference_config,
    get_model_config,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def _generate_deterministic_mock_embedding(text: str, dimensions: int = 1024) -> list[float]:
    """Generate normalized deterministic pseudo-embedding for demo mode / testing."""
    h = hashlib.sha256(text.encode("utf-8")).digest()
    vals = [(b / 255.0) - 0.5 for b in h]
    # Tile to dimensions
    vec = (vals * (dimensions // len(vals) + 1))[:dimensions]
    # Normalize
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def get_embeddings(texts: list[str]) -> list[list[float]]:
    """Compute 1024-dimensional embeddings for a list of text strings."""
    if not texts:
        return []

    cfg = get_model_config()["embeddings"]
    model_name = cfg.get("model", "BAAI/bge-m3")
    dims = cfg.get("dimensions", 1024)

    if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
        logger.info("Using mock embeddings for %d text items (Demo mode)", len(texts))
        return [_generate_deterministic_mock_embedding(t, dims) for t in texts]

    from huggingface_hub import InferenceClient

    inf_cfg = get_inference_config()
    retries = inf_cfg.get("max_retries", 3)
    timeout = inf_cfg.get("timeout_seconds", 60)
    backoff = inf_cfg.get("backoff_factor", 2.0)

    client = InferenceClient(token=HF_API_TOKEN, timeout=timeout)
    results: list[list[float]] = []

    # Process in batches of 16 to avoid payload limits
    batch_size = 16
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        success = False
        last_error = None

        for attempt in range(retries):
            try:
                emb_res = client.feature_extraction(batch, model=model_name)
                # Parse response: can be nested list or numpy-like
                if hasattr(emb_res, "tolist"):
                    emb_list = emb_res.tolist()
                elif isinstance(emb_res, list):
                    emb_list = emb_res
                else:
                    emb_list = list(emb_res)

                # Ensure each embedding is 1D list of floats
                for item in emb_list:
                    if isinstance(item, list) and isinstance(item[0], list):
                        # Mean pooling if token-level embeddings returned
                        pooled = [sum(col) / len(col) for col in zip(*item)]
                        results.append(pooled[:dims])
                    else:
                        results.append(list(item)[:dims])
                success = True
                break
            except Exception as exc:
                last_error = exc
                wait_sec = backoff ** attempt
                logger.warning(
                    "Embedding call failed (attempt %d/%d): %s. Retrying in %.1fs",
                    attempt + 1,
                    retries,
                    exc,
                    wait_sec,
                )
                time.sleep(wait_sec)

        if not success:
            logger.error("Embedding generation failed permanently: %s. Falling back to mock embeddings.", last_error)
            results.extend([_generate_deterministic_mock_embedding(t, dims) for t in batch])

    return results


def get_single_embedding(text: str) -> list[float]:
    """Helper to embed a single query string."""
    return get_embeddings([text])[0]
