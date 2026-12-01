"""Shared retrieval + LLM answer logic, channel-agnostic and department-aware.

Both bot.py (Telegram) and whatsapp_bot.py (future) call into this instead
of duplicating retrieval/LLM code.  Retrieval uses hybrid search (vector +
full-text with RRF) over the documents uploaded via the admin dashboard,
falling back to local keyword search over sample_docs.py if Supabase/OpenAI
aren't configured.

Supports per-department document isolation: each department has its own
document set and system prompt, so one RAG installation serves HR,
Engineering, Finance, etc. as separate knowledge bases.
"""

import logging
from typing import Optional

from sqlalchemy import text as sql_text

import vector_retrieval
import vertex_client
from db_client import get_pool
from reranker import rerank
from retrieval import search as keyword_search
from token_tracking import log_usage

logger = logging.getLogger(__name__)

DEFAULT_SYSTEM_PROMPT = (
    "You are a knowledgeable assistant for {company}'s {department} department. "
    "Answer the question using ONLY the context provided below. If the context "
    "does not contain enough information to answer, say so clearly and suggest "
    "the employee contact the relevant department directly - do not make anything "
    "up. Always cite the source document/clause for each fact you state. Reply "
    "in the same language as the question."
)

LOW_CONFIDENCE_ANSWER = (
    "I found some information but I'm not confident it fully answers your question. "
    "Please rephrase or contact {department} directly for a definitive answer."
)

NO_MATCH_ANSWER = (
    "Sorry, I couldn't find anything relevant in the {department} knowledge base. "
    "Try rephrasing your question, or contact the {department} team directly."
)


def _get_system_prompt(department: str = "general") -> str:
    pool = get_pool()
    if pool is None:
        return DEFAULT_SYSTEM_PROMPT

    try:
        with pool.connect() as conn:
            row = conn.execute(
                sql_text("SELECT value FROM settings WHERE key = :key AND department = :department"),
                {"key": "system_prompt", "department": department},
            ).mappings().first()
            if row:
                return row["value"]

            if department != "general":
                row = conn.execute(
                    sql_text("SELECT value FROM settings WHERE key = :key AND department = :department"),
                    {"key": "system_prompt", "department": "general"},
                ).mappings().first()
                if row:
                    return row["value"]
    except Exception:
        logger.exception("Failed to fetch system_prompt setting; using default.")
    return DEFAULT_SYSTEM_PROMPT


def _format_context(docs: list[dict]) -> str:
    return "\n\n".join(f"[{doc['source']}]\n{doc['text']}" for doc in docs)


def _llm_synthesize(
    query: str, docs: list[dict], company: str, department: str
) -> Optional[str]:
    context = _format_context(docs)
    dept_label = department if department != "general" else "general"
    system_prompt = (
        _get_system_prompt(department)
        .replace("{company}", company)
        .replace("{department}", dept_label)
    )
    user_prompt = f"Context:\n{context}\n\nQuestion: {query}"

    answer, usage = vertex_client.generate(system_prompt, user_prompt)
    if answer and usage:
        log_usage(
            "chat",
            vertex_client.GENERATION_MODEL,
            usage["prompt_tokens"],
            usage["completion_tokens"],
        )
    return answer


def _retrieve(
    query: str, top_k: int, department: Optional[str] = None
) -> Optional[list[dict]]:
    candidates = vector_retrieval.search(
        query, top_k=top_k * 3, department=department
    )
    if candidates is not None:
        return rerank(query, candidates, top_k=top_k)
    return keyword_search(query, top_k=top_k)


def _assess_confidence(docs: list[dict]) -> str:
    """Return 'high', 'low', or 'none' based on retrieval quality."""
    if not docs:
        return "none"

    top_similarity = max(d.get("similarity", 0.0) for d in docs)
    top_rrf = max(d.get("rrf_score", 0.0) for d in docs)

    if top_similarity >= 0.45 or top_rrf >= 0.025:
        return "high"
    if top_similarity >= 0.30:
        return "low"
    return "none"


def _log_question(
    channel: str,
    query: str,
    result: dict,
    lang: Optional[str],
    department: str,
):
    pool = get_pool()
    if pool is None:
        return
    try:
        with pool.connect() as conn:
            conn.execute(
                sql_text(
                    "INSERT INTO questions_log "
                    "(channel, question, answer, matched_sources, generated_by, lang, department) "
                    "VALUES (:channel, :question, :answer, :matched_sources, :generated_by, :lang, :department)"
                ),
                {
                    "channel": channel,
                    "question": query,
                    "answer": result["answer"],
                    "matched_sources": result["sources"],
                    "generated_by": result["generated_by"],
                    "lang": lang,
                    "department": department,
                },
            )
            conn.commit()
    except Exception:
        logger.exception("Failed to log question to Cloud SQL.")


def get_answer(
    query: str,
    company: str = "the company",
    top_k: int = 5,
    channel: str = "telegram",
    lang: Optional[str] = None,
    department: str = "general",
) -> dict:
    """Return {"answer": str, "sources": [str], "generated_by": "llm"|"retrieval"|"none",
    "confidence": "high"|"low"|"none", "department": str}."""
    dept_label = department if department != "general" else "the relevant department"

    docs = _retrieve(query, top_k=top_k, department=department)
    confidence = _assess_confidence(docs or [])

    if confidence == "none" or not docs:
        result = {
            "answer": NO_MATCH_ANSWER.replace("{department}", dept_label),
            "sources": [],
            "generated_by": "none",
            "confidence": "none",
            "department": department,
        }
    elif confidence == "low":
        llm_answer = _llm_synthesize(query, docs, company, department)
        if llm_answer:
            caveat = LOW_CONFIDENCE_ANSWER.replace("{department}", dept_label)
            result = {
                "answer": f"{llm_answer}\n\n---\n_{caveat}_",
                "sources": [d["source"] for d in docs],
                "generated_by": "llm",
                "confidence": "low",
                "department": department,
            }
        else:
            verbatim = "\n\n---\n\n".join(f"\U0001F4C4 {d['source']}\n{d['text']}" for d in docs)
            result = {
                "answer": verbatim,
                "sources": [d["source"] for d in docs],
                "generated_by": "retrieval",
                "confidence": "low",
                "department": department,
            }
    else:
        llm_answer = _llm_synthesize(query, docs, company, department)
        if llm_answer:
            result = {
                "answer": llm_answer,
                "sources": [d["source"] for d in docs],
                "generated_by": "llm",
                "confidence": "high",
                "department": department,
            }
        else:
            verbatim = "\n\n---\n\n".join(f"\U0001F4C4 {d['source']}\n{d['text']}" for d in docs)
            result = {
                "answer": verbatim,
                "sources": [d["source"] for d in docs],
                "generated_by": "retrieval",
                "confidence": "high",
                "department": department,
            }

    _log_question(channel, query, result, lang, department)
    return result
