"""Map-reduce summarization and structured study outputs using Qwen2.5-72B-Instruct, Groq, and Extractive NLP."""
from __future__ import annotations

import re
import time
from typing import Any

from agentdesk.core.config import (
    DEMO_MODE,
    GROQ_API_KEY,
    HF_API_TOKEN,
    get_inference_config,
    get_model_config,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)

PROMPTS = {
    "short": (
        "Provide a clear, high-level summary (3 thorough paragraphs) of the following content in {language}. "
        "Highlight the primary thesis, key context, methodology, and concluding takeaways.\n\nContent:\n{content}"
    ),
    "detailed": (
        "You are an expert academic tutor and university professor. Generate thorough, master-level comprehensive study notes from the following content in {language}.\n"
        "Structure your output using clear Markdown headings:\n"
        "# 📖 Comprehensive Study Guide & Notes\n\n"
        "## 1. Executive Summary & Core Motivation\n"
        "Thorough 2-paragraph overview explaining the core thesis, significance, and context.\n\n"
        "## 2. In-Depth Conceptual Architecture & Breakdown\n"
        "- Divide into structured sub-sections.\n"
        "- Detail every key concept, formula, algorithm, mechanism, and supporting evidence.\n"
        "- Use bold emphasis for key technical terms.\n\n"
        "## 3. Concrete Examples, Applications & Case Studies\n"
        "- Highlight practical real-world applications or problem scenarios discussed.\n\n"
        "## 4. Nuances, Edge Cases & Common Misconceptions\n"
        "- Important distinctions, pitfalls, or tricky concepts students often get wrong.\n\n"
        "## 5. High-Yield Review Takeaways & Formulas\n"
        "- Bullet points of essential definitions, facts, and equations.\n\n"
        "Content:\n{content}"
    ),
    "key_points": (
        "Extract the top 10 most critical takeaways and core principles from this content in {language}. "
        "Format as detailed markdown bullet points with bold keywords and thorough context.\n\nContent:\n{content}"
    ),
    "glossary": (
        "Create an exhaustive glossary of key terms, technical concepts, acronyms, and formulas mentioned in this content in {language}. "
        "Format as: **Term**: In-depth definition, context, and practical significance.\n\nContent:\n{content}"
    ),
    "flashcards": (
        "You are an elite academic professor. Generate 10 to 14 in-depth, TOPIC-WISED study revision cards based strictly on the provided content in {language}.\n"
        "CRITICAL: Do NOT write questions. Flashcards must be topic-based conceptual study blocks organized by topic.\n\n"
        "Format each flashcard strictly as:\n"
        "**Topic**: [Specific Subject / Mechanism Name]\n"
        "**Key Concept & Definition**: [Thorough conceptual definition of this topic]\n"
        "**Core Mechanism & Principles**: [Detailed explanation of how this works, steps, rules, or formulas]\n"
        "**Practical Application & Takeaway**: [Real-world example or high-yield exam point]\n"
        "---\n\nContent:\n{content}"
    ),
    "quiz": (
        "You are an expert university examiner. Generate 6 to 8 genuine, rigorous multiple-choice test questions based on the provided content in {language}.\n"
        "CRITICAL REQUIREMENTS:\n"
        "- Questions must test deep conceptual understanding, critical analysis, or problem-solving (NO superficial questions, NO verbatim sentence repeating).\n"
        "- Provide 4 distinct, plausible options (A, B, C, D).\n"
        "- Specify the correct answer with a thorough explanation of why it is correct and why other choices are wrong.\n\n"
        "Format each question strictly as:\n"
        "**Question [X]**: [Genuine conceptual question]\n"
        "- **A)** [Option A]\n"
        "- **B)** [Option B]\n"
        "- **C)** [Option C]\n"
        "- **D)** [Option D]\n\n"
        "*Correct Answer*: **[Letter]** — *Detailed Explanation*: [Complete explanation based on the material.]\n\n"
        "Content:\n{content}"
    ),
    "timeline": (
        "You are an expert lecture analyst. Construct a chronological 10% interval progress breakdown of this content in {language}.\n"
        "Divide the material across 10 progression intervals (0%, 10%, 20%, 30%, 40%, 50%, 60%, 70%, 80%, 90%):\n\n"
        "For each 10% interval milestone:\n"
        "### ⏱️ [MM:SS] (X% Milestone) — [Descriptive Phase Title]\n"
        "- **What Was Spoken / Discussed**: Exact quote or direct account of what the speaker explained in this section.\n"
        "- **Core Academic Concept**: In-depth explanation of the main topic or principle taught in this interval.\n"
        "- **Key Terminology**: Any technical terms or formulas introduced.\n\n"
        "Content:\n{content}"
    ),
}


def _call_groq(prompt: str, system_prompt: str = "You are AgentDesk, an expert AI academic tutor.") -> str | None:
    """Call Groq API (Qwen 3.8 / GPT-OSS) if GROQ_API_KEY is configured with automatic retry on 429."""
    if not GROQ_API_KEY:
        return None
    try:
        import requests
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        for groq_model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
            for attempt in range(2):
                try:
                    payload = {
                        "model": groq_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 4096,
                    }
                    resp = requests.post(url, headers=headers, json=payload, timeout=60)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        if content and content.strip():
                            logger.info("Successfully generated summary via Groq %s.", groq_model)
                            return content.strip()
                    elif resp.status_code == 429:
                        logger.warning("Groq rate limit (429) hit on %s; waiting 2s before retry...", groq_model)
                        time.sleep(2.0)
                except Exception as e:
                    logger.warning("Groq model %s failed: %s", groq_model, e)
                    time.sleep(1.0)
    except Exception as exc:
        logger.warning("Groq inference call failed: %s", exc)
    return None


def _call_llm(prompt: str, system_prompt: str = "You are AgentDesk, an expert AI academic tutor and research assistant.") -> str | None:
    """Call Groq first, then Qwen2.5-72B-Instruct via HF InferenceClient."""
    # 1. Try Groq FIRST if configured (free, fast, and high-quality)
    if GROQ_API_KEY:
        groq_res = _call_groq(prompt, system_prompt)
        if groq_res:
            return groq_res

    if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
        return (
            "### 📝 Generated Study Output (Demo Mode)\n\n"
            "- **Main Concept**: Fundamental principles of the topic.\n"
            "- **Core Insights**: Key theoretical foundations and real-world applications.\n"
            "- **Study Tip**: Review key terms and practice active recall.\n\n"
            "> Note: Set a valid `HF_API_TOKEN` or `GROQ_API_KEY` to generate live AI summaries."
        )

    # 2. Try Hugging Face InferenceClient
    from huggingface_hub import InferenceClient

    models = get_model_config()["llm"]
    primary = models.get("primary", "Qwen/Qwen2.5-72B-Instruct")
    fallback = models.get("fallback", "meta-llama/Llama-3.3-70B-Instruct")

    inf_cfg = get_inference_config()
    retries = min(inf_cfg.get("max_retries", 3), 1)  # max 1 retry since HF returns 402 immediately
    timeout = min(inf_cfg.get("timeout_seconds", 90), 15)  # 15s timeout for fast fallback to extractive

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
                if isinstance(exc, StopIteration) or "402" in err_str or "403" in err_str or "Payment Required" in err_str or "StopIteration" in type(exc).__name__:
                    # Cloud provider routing or credit limitation - skip further retries
                    break
                time.sleep(1.0 * (attempt + 1))

    logger.warning("LLM call failed across all cloud models.")
    return None


def _extractive_study_output(full_text: str, kind: str = "detailed", language: str = "English") -> str:
    """Generate intelligent, document-specific study notes directly from extracted text."""
    cleaned = full_text.strip()
    if not cleaned:
        return "No text available to summarize."

    # Extract clean sentences
    raw_sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', cleaned) if len(s.strip()) > 15]
    if not raw_sentences:
        raw_sentences = [cleaned]

    # Keyword frequency scoring
    words = re.findall(r'\b[A-Za-z0-9_-]+\b', cleaned.lower())
    stopwords = {
        'the', 'a', 'an', 'and', 'or', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
        'as', 'is', 'was', 'are', 'were', 'will', 'has', 'have', 'had', 'been', 'which',
        'this', 'that', 'these', 'those', 'from', 'it', 'its', 'can', 'may', 'could', 'should',
        'not', 'but', 'into', 'about', 'more', 'over', 'after', 'than', 'them', 'they'
    }
    freq: dict[str, int] = {}
    for w in words:
        if w not in stopwords and len(w) > 2:
            freq[w] = freq.get(w, 0) + 1

    scored_sentences = []
    for s in raw_sentences:
        sw = re.findall(r'\b[A-Za-z0-9_-]+\b', s.lower())
        score = sum(freq.get(w, 0) for w in sw) / (len(sw) + 1) if sw else 0
        scored_sentences.append((score, s))

    # Sort descending by importance
    ranked = sorted(scored_sentences, key=lambda x: x[0], reverse=True)
    top_sentences = [s for _, s in ranked[:12]]

    # Extract definitions or key assertions
    definitions = [s for s in raw_sentences if re.search(r'\b(is|are|defined as|refers to|means|represents|marks|aims to)\b', s, re.IGNORECASE)]
    if not definitions:
        definitions = top_sentences[:5]

    kind_key = kind.lower().replace(" ", "_")

    if kind_key in ["short"]:
        summary_paras = " ".join(top_sentences[:3])
        if len(top_sentences) > 3:
            summary_paras += "\n\n" + " ".join(top_sentences[3:6])
        return f"### 📄 High-Level Summary\n\n{summary_paras}"

    elif kind_key in ["key_points"]:
        bullets = "\n".join([f"- **Key Takeaway**: {s}" for s in top_sentences[:8]])
        return f"### 📌 Critical Key Points\n\n{bullets}"

    elif kind_key in ["glossary"]:
        glossary_items = []
        for s in definitions[:8]:
            m = re.match(r'^([A-Z][A-Za-z0-9\s]{2,25})\b', s)
            term = m.group(1).strip() if m else "Concept"
            glossary_items.append(f"- **{term}**: {s}")
        return "### 📖 Glossary & Key Definitions\n\n" + "\n".join(glossary_items)

    elif kind_key in ["flashcards"]:
        # Group sentences into topic clusters by keyword overlap
        cards = []
        # Collect the top unique key terms from the content
        top_terms = sorted(freq.items(), key=lambda x: x[1], reverse=True)
        key_terms = [t for t, _ in top_terms if len(t) > 4][:20]

        # Pair each top-scored sentence with a key term heading
        for i, s in enumerate(top_sentences[:8], 1):
            # Find the highest-frequency word in this sentence as the topic
            sw = re.findall(r'\b[A-Za-z0-9_-]+\b', s.lower())
            best_term = max(sw, key=lambda w: freq.get(w, 0)) if sw else ""
            # Find a full capitalized term from key_terms that contains this word
            topic_match = next(
                (t for t in key_terms if best_term and best_term in t.lower()),
                None
            )
            # Fallback: extract leading capitalized phrase from sentence
            if not topic_match:
                cap_m = re.match(r'^([A-Z][A-Za-z0-9\s]{2,30})\b', s)
                topic_match = cap_m.group(1).strip() if cap_m else f"Core Topic {i}"

            # Find a definition sentence from real content
            def_sentences = [d for d in definitions if any(
                w in d.lower() for w in re.findall(r'\b[A-Za-z0-9_-]+\b', s.lower()) if len(w) > 4
            )]
            mechanism_text = def_sentences[0] if def_sentences else s

            # Pull related application from a different ranked sentence
            app_idx = min(i + 3, len(top_sentences) - 1)
            app_text = top_sentences[app_idx] if app_idx < len(top_sentences) else s

            cards.append(
                f"**Topic**: {topic_match.title()}\n"
                f"**Key Concept & Definition**: {s}\n"
                f"**Core Mechanism & Principles**: {mechanism_text}\n"
                f"**Practical Application & Takeaway**: {app_text}\n"
                f"---"
            )
        return "\n\n".join(cards)

    elif kind_key in ["quiz"]:
        # Build genuine questions from actual content by varying stems and options
        quiz_items = []
        # Collect distinct key terms per sentence for distractors
        top_terms_per_sent = []
        for s in top_sentences[:8]:
            sw = [w for w in re.findall(r'\b[A-Za-z][A-Za-z0-9_-]+\b', s) if len(w) > 4 and w.lower() not in stopwords]
            top_terms_per_sent.append(sw)

        question_stems = [
            "According to the material, which of the following best describes {}?",
            "What is the primary significance of {} as discussed in the content?",
            "Which statement most accurately explains {} based on the source material?",
            "How does the content characterize {}?",
            "Which of the following conclusions about {} is best supported by the material?",
        ]

        for i, s in enumerate(top_sentences[:5], 1):
            # Extract subject of question from the sentence's most prominent term
            terms = top_terms_per_sent[i - 1] if i - 1 < len(top_terms_per_sent) else []
            subject = terms[0] if terms else "this core concept"

            stem_template = question_stems[(i - 1) % len(question_stems)]
            question_text = stem_template.format(subject)

            # Option A is the correct paraphrase from the text
            correct_opt = s[:130].rstrip(",;") + ("…" if len(s) > 130 else "")

            # Distractors from other high-scored sentences
            dist_pool = [t for j, t in enumerate(top_sentences) if j != i - 1]
            opt_b = dist_pool[0][:100].rstrip(",;") + "…" if len(dist_pool) > 0 else "An unrelated secondary finding from outside the scope of this material."
            opt_c = dist_pool[1][:100].rstrip(",;") + "…" if len(dist_pool) > 1 else "A common misconception that is explicitly refuted by the author."
            opt_d_terms = top_terms_per_sent[(i) % len(top_terms_per_sent)] if top_terms_per_sent else []
            opt_d = f"A theoretical edge case involving {opt_d_terms[0] if opt_d_terms else 'an unrelated concept'} not supported by the main discussion."

            quiz_items.append(
                f"**Question {i}**: {question_text}\n\n"
                f"- **A)** {correct_opt}\n"
                f"- **B)** {opt_b}\n"
                f"- **C)** {opt_c}\n"
                f"- **D)** {opt_d}\n\n"
                f"*Correct Answer*: **A** — *Explanation*: The source text directly states: \"{s[:180]}\"\n"
            )
        return "### ❓ Multiple-Choice Study Quiz\n\n" + "\n\n".join(quiz_items)

    else:
        # Detailed Study Notes (Default)
        exec_summary = " ".join(top_sentences[:3])
        insights = "\n".join([f"- {s}" for s in top_sentences[3:8]])
        defs_bullets = "\n".join([f"- **Concept Analysis**: {s}" for s in definitions[:5]])
        return (
            f"### 📘 Comprehensive Study Notes\n\n"
            f"#### 🎯 Executive Summary\n{exec_summary}\n\n"
            f"#### 🔍 Core Insights & Findings\n{insights}\n\n"
            f"#### 📑 In-Depth Analysis & Definitions\n{defs_bullets}\n\n"
            f"#### 💡 Review Questions for Active Recall\n"
            f"1. How do the primary principles of this material apply in practice?\n"
            f"2. What are the key takeaways regarding the documented findings?\n"
        )


def generate_one_line_summary(full_text: str, title: str = "") -> str:
    """Generate a crisp, high-impact one-line executive summary of what the content is all about."""
    cleaned = full_text.strip()
    if not cleaned:
        return f"Study content and reference material for {title or 'the uploaded document'}."

    prompt = (
        "In ONE single clear, factual, and informative sentence (maximum 30 words), "
        "explain exactly what this video, lecture, or document is all about. "
        "State the main subject, the key individuals or themes involved, and the primary objective.\n\n"
        f"Title: {title}\n"
        f"Content excerpt:\n{cleaned[:3000]}"
    )
    llm_res = _call_llm(prompt, system_prompt="You are an expert academic editor. Respond with exactly one informative summary sentence.")
    if llm_res and len(llm_res.strip()) > 15:
        res = llm_res.strip().strip('"').strip("'")
        # Extract first sentence
        first_sentence = re.split(r'(?<=[.!?])\s+', res)[0].strip()
        if len(first_sentence) > 15:
            return first_sentence

    # Extractive fallback
    raw_sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', cleaned) if 20 < len(s.strip()) < 220]
    if raw_sentences:
        # Check for topical or introductory indicator keywords
        indicators = ["announc", "introduc", "crew", "mission", "artemis", "discuss", "explain", "present", "overview", "focus", "covers", "study", "lecture", "report", "aims", "purpose"]
        for s in raw_sentences[:6]:
            if any(w in s.lower() for w in indicators):
                return s
        return raw_sentences[0]

    if title:
        return f"A structured study guide and thematic overview covering the key concepts in {title}."
    return "A structured study guide and thematic overview covering the core concepts of the provided material."


def generate_summary(
    full_text: str,
    kind: str = "detailed",
    language: str = "English",
    max_chunk_words: int = 3500,
) -> str:
    """Generate on-demand output using LLM or intelligent extractive analysis."""
    if DEMO_MODE:
        return (
            "### 📝 Generated Study Output (Demo Mode)\n\n"
            "- **Key Topic**: Important lecture and study concepts.\n"
            "- **Core Insights**: Detailed analysis of the source material.\n"
            "- **Review Points**: Practice active recall and key definitions.\n"
        )

    words = full_text.split()
    kind_lower = kind.lower().replace(" ", "_")
    template = PROMPTS.get(kind_lower, PROMPTS["detailed"])

    # If fits comfortably in one context window
    if len(words) <= max_chunk_words:
        prompt = template.format(language=language, content=full_text)
        llm_output = _call_llm(prompt)
        if llm_output:
            return llm_output

    else:
        # Map-Reduce for large documents
        logger.info("Content length (%d words) exceeds %d words. Running map-reduce...", len(words), max_chunk_words)
        chunk_summaries: list[str] = []
        step = max_chunk_words
        num_chunks = (len(words) + step - 1) // step

        for i in range(num_chunks):
            sub_text = " ".join(words[i * step : (i + 1) * step])
            map_prompt = f"Summarize key facts and concepts from Section {i+1} in {language}:\n\n{sub_text}"
            chunk_sum = _call_llm(map_prompt)
            if chunk_sum:
                chunk_summaries.append(chunk_sum)

        if chunk_summaries:
            combined_intermediate = "\n\n---\n\n".join(chunk_summaries)
            reduce_prompt = template.format(language=language, content=combined_intermediate)
            llm_output = _call_llm(reduce_prompt)
            if llm_output:
                return llm_output

    # Intelligent document-specific extractive fallback if cloud LLMs unavailable
    logger.info("Generating intelligent extractive study output from actual document content...")
    return _extractive_study_output(full_text, kind=kind, language=language)
