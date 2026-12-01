"""Lightweight reranker: scores retrieved chunks against the actual question
using keyword overlap, source title matching, and the existing similarity/RRF
scores from hybrid search. No external API needed.

Sits between retrieval and LLM generation:
  query → hybrid_search (top 15) → reranker (top 5) → LLM
"""

import re

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "for", "and", "or", "what", "how", "do", "does", "i", "my",
    "can", "will", "it", "this", "that", "yang", "dan", "atau", "adalah",
    "untuk", "saya", "ke", "di", "ini", "itu", "with", "from", "by", "at",
}


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z0-9']+", text.lower())
    return {t for t in tokens if t not in _STOPWORDS and len(t) > 1}


def _keyword_overlap_score(query_tokens: set[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    doc_tokens = _tokenize(text)
    overlap = query_tokens & doc_tokens
    return len(overlap) / len(query_tokens)


def _exact_phrase_bonus(query: str, text: str) -> float:
    """Bonus if the query (or a significant substring) appears verbatim."""
    query_lower = query.lower().strip()
    text_lower = text.lower()

    if query_lower in text_lower:
        return 0.3

    words = query_lower.split()
    if len(words) >= 3:
        for i in range(len(words) - 2):
            trigram = " ".join(words[i : i + 3])
            if trigram in text_lower:
                return 0.15

    return 0.0


def _source_title_bonus(query_tokens: set[str], source: str) -> float:
    """Bonus if query terms appear in the document/source title."""
    source_tokens = _tokenize(source)
    overlap = query_tokens & source_tokens
    if overlap:
        return 0.1 * len(overlap)
    return 0.0


def rerank(query: str, docs: list[dict], top_k: int = 5) -> list[dict]:
    """Rerank docs by combining hybrid search scores with keyword and phrase
    matching signals. Returns top_k best matches."""
    if not docs or len(docs) <= top_k:
        return docs

    query_tokens = _tokenize(query)

    scored = []
    for doc in docs:
        rrf = doc.get("rrf_score", 0.0)
        sim = doc.get("similarity", 0.0)

        keyword_score = _keyword_overlap_score(query_tokens, doc.get("text", ""))
        phrase_bonus = _exact_phrase_bonus(query, doc.get("text", ""))
        title_bonus = _source_title_bonus(query_tokens, doc.get("source", ""))

        final_score = (
            rrf * 20.0
            + sim * 1.0
            + keyword_score * 0.5
            + phrase_bonus
            + title_bonus
        )

        entry = doc.copy()
        entry["rerank_score"] = final_score
        scored.append(entry)

    scored.sort(key=lambda d: d["rerank_score"], reverse=True)
    return scored[:top_k]
