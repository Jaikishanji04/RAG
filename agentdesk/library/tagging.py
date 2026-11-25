"""Auto-tagging and organization utilities for AgentDesk Library."""
from __future__ import annotations

import re
from collections import Counter

STOPWORDS = {
    "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "of", "with",
    "by", "from", "up", "about", "into", "over", "after", "is", "are", "was",
    "were", "be", "been", "being", "have", "has", "had", "do", "does", "did",
    "this", "that", "these", "those", "it", "its", "they", "them", "their",
    "what", "which", "who", "when", "where", "why", "how", "all", "any",
    "both", "each", "few", "more", "most", "other", "some", "such", "no",
    "nor", "not", "only", "own", "same", "so", "than", "too", "very", "can",
    "will", "just", "should", "now", "key", "points", "notes", "summary",
    "lecture", "document", "chapter", "slide", "page", "section"
}


def suggest_tags(title: str, text: str, max_tags: int = 5) -> list[str]:
    """Auto-suggest descriptive topic tags based on title and content analysis."""
    combined = f"{title} {text}".lower()
    words = re.findall(r"\b[a-z]{3,20}\b", combined)

    filtered = [w for w in words if w not in STOPWORDS]
    if not filtered:
        return ["study"]

    counts = Counter(filtered)
    top_candidates = [word for word, _ in counts.most_common(max_tags * 2)]

    # Filter out near duplicates / substrings
    unique_tags: list[str] = []
    for tag in top_candidates:
        if not any(tag in existing or existing in tag for existing in unique_tags):
            unique_tags.append(tag)
        if len(unique_tags) >= max_tags:
            break

    return unique_tags or ["general"]
