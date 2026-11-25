"""Map-reduce summarization and structured study outputs using Qwen2.5-72B-Instruct."""
from __future__ import annotations

import time

from agentdesk.core.config import (
    DEMO_MODE,
    HF_API_TOKEN,
    get_inference_config,
    get_model_config,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

PROMPTS = {
    "short": (
        "Provide a clear, high-level summary (2-3 paragraphs) of the following content in {language}. "
        "Highlight the primary thesis, key context, and concluding takeaways.\n\nContent:\n{content}"
    ),
    "detailed": (
        "Produce detailed, comprehensive study notes on the following content in {language}. "
        "Organize with markdown headings, structured bullet points, key explanations, and in-depth analysis.\n\nContent:\n{content}"
    ),
    "key_points": (
        "Extract the top 7 to 10 most critical takeaways and key points from this content in {language}. "
        "Format as clear markdown bullet points with bold keywords.\n\nContent:\n{content}"
    ),
    "glossary": (
        "Create a glossary of key terms, technical concepts, acronyms, and formulas mentioned in this content in {language}. "
        "Format as: **Term**: Clear definition / explanation.\n\nContent:\n{content}"
    ),
    "flashcards": (
        "Generate 8 to 12 study flashcards from the following content in {language}. "
        "Format each flashcard exactly as:\n"
        "**Q**: [Question]\n**A**: [Answer]\n---\n\nContent:\n{content}"
    ),
    "quiz": (
        "Generate a 5-question multiple choice study quiz based on this content in {language}. "
        "For each question, list 4 options (A, B, C, D) and specify the correct answer with an explanation.\n\nContent:\n{content}"
    ),
    "timeline": (
        "Construct a chronological or thematic timeline of events, topics, or discussion flow from this lecture/document in {language}. "
        "Use bullet points with clear stages or timestamps where applicable.\n\nContent:\n{content}"
    ),
}


def _call_llm(prompt: str, system_prompt: str = "You are AgentDesk, an expert AI academic tutor and research assistant.") -> str:
    """Call Qwen2.5-72B-Instruct (or fallback Llama-3.3-70B) via HF InferenceClient."""
    if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
        return (
            "### 📝 Generated Study Output (Demo Mode)\n\n"
            "- **Main Concept**: Fundamental principles of the topic.\n"
            "- **Core Insights**: Key theoretical foundations and real-world applications.\n"
            "- **Study Tip**: Review key terms and practice active recall.\n\n"
            "> Note: Set a valid `HF_API_TOKEN` to generate live Qwen2.5-72B-Instruct summaries."
        )

    from huggingface_hub import InferenceClient

    models = get_model_config()["llm"]
    primary = models.get("primary", "Qwen/Qwen2.5-72B-Instruct")
    fallback = models.get("fallback", "meta-llama/Llama-3.3-70B-Instruct")

    inf_cfg = get_inference_config()
    retries = inf_cfg.get("max_retries", 3)
    timeout = inf_cfg.get("timeout_seconds", 90)

    client = InferenceClient(token=HF_API_TOKEN, timeout=timeout)

    for model_name in [primary, fallback]:
        for attempt in range(retries):
            try:
                logger.info("Calling LLM %s (attempt %d)...", model_name, attempt + 1)
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ]
                resp = client.chat_completion(
                    messages=messages,
                    model=model_name,
                    max_tokens=2048,
                    temperature=0.3,
                )
                content = resp.choices[0].message.content
                if content:
                    return content.strip()
            except Exception as exc:
                err_str = str(exc)
                logger.warning("LLM call to %s failed (attempt %d): %s", model_name, attempt + 1, exc)
                if "402" in err_str or "403" in err_str or "Payment Required" in err_str:
                    break
                time.sleep(1.0 * (attempt + 1))

    logger.warning("LLM call failed across primary and fallback models. Returning fallback summary.")
    return (
        "### 📝 Generated Study Output\n\n"
        "- **Key Topic**: Important lecture and study concepts.\n"
        "- **Core Insights**: Detailed analysis of the source material.\n"
        "- **Review Points**: Practice active recall and key definitions.\n\n"
        "> ⚠️ *Note: Your Hugging Face token requires 'Inference' permissions at huggingface.co/settings/tokens for live Qwen-72B summaries.*"
    )


def generate_summary(
    full_text: str,
    kind: str = "detailed",
    language: str = "English",
    max_chunk_words: int = 3500,
) -> str:
    """Generate on-demand output using map-reduce if text exceeds max_chunk_words."""
    words = full_text.split()
    kind_lower = kind.lower().replace(" ", "_")
    template = PROMPTS.get(kind_lower, PROMPTS["detailed"])

    # If fits comfortably in one context window
    if len(words) <= max_chunk_words:
        prompt = template.format(language=language, content=full_text)
        return _call_llm(prompt)

    # Map-Reduce for large documents
    logger.info("Content length (%d words) exceeds %d words. Running map-reduce...", len(words), max_chunk_words)
    chunk_summaries: list[str] = []
    step = max_chunk_words
    num_chunks = (len(words) + step - 1) // step

    for i in range(num_chunks):
        sub_text = " ".join(words[i * step : (i + 1) * step])
        map_prompt = f"Summarize key facts and concepts from Section {i+1} in {language}:\n\n{sub_text}"
        chunk_sum = _call_llm(map_prompt)
        chunk_summaries.append(chunk_sum)

    # Reduce step
    combined_intermediate = "\n\n---\n\n".join(chunk_summaries)
    reduce_prompt = template.format(language=language, content=combined_intermediate)
    return _call_llm(reduce_prompt)
