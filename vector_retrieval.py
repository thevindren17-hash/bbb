"""Hybrid search over Cloud SQL: vector similarity + full-text search merged
with Reciprocal Rank Fusion (RRF), via the hybrid_search() Postgres function.
Supports department filtering and a configurable similarity threshold so
low-relevance results are discarded instead of being fed to the LLM.

Falls back gracefully: returns None when Cloud SQL/Vertex AI aren't
configured, so answer_engine.py can drop to local keyword retrieval.
"""

import logging
import os
from typing import Optional

from sqlalchemy import text as sql_text

import vertex_client
from db_client import get_pool

logger = logging.getLogger(__name__)

DEFAULT_SIMILARITY_THRESHOLD = float(os.environ.get("SIMILARITY_THRESHOLD", "0.30"))


def search(
    query: str,
    top_k: int = 5,
    department: Optional[str] = None,
    similarity_threshold: Optional[float] = None,
) -> Optional[list[dict]]:
    """Return [{"source": str, "text": str, "department": str, "similarity": float, "rrf_score": float}]
    or None if unavailable."""
    pool = get_pool()
    if pool is None:
        return None

    embedding = vertex_client.embed(query)
    if embedding is None:
        return None

    threshold = similarity_threshold if similarity_threshold is not None else DEFAULT_SIMILARITY_THRESHOLD
    # pgvector reads a bracketed literal like '[0.1,0.2,...]' cast to vector -
    # avoids pulling in the separate `pgvector` pip package just for this.
    embedding_literal = "[" + ",".join(str(v) for v in embedding) + "]"

    try:
        with pool.connect() as conn:
            rows = conn.execute(
                sql_text(
                    "SELECT * FROM hybrid_search("
                    "query_embedding := CAST(:embedding AS vector), "
                    "query_text := :query_text, "
                    "match_count := :match_count, "
                    "filter_department := :filter_department, "
                    "similarity_threshold := :similarity_threshold)"
                ),
                {
                    "embedding": embedding_literal,
                    "query_text": query,
                    "match_count": top_k,
                    "filter_department": department,
                    "similarity_threshold": threshold,
                },
            ).mappings().all()
    except Exception:
        logger.exception("Cloud SQL hybrid search failed.")
        return None

    if not rows:
        return None

    return [
        {
            "source": row.get("source", ""),
            "text": row.get("content", ""),
            "department": row.get("department", "general"),
            "similarity": row.get("similarity", 0.0),
            "rrf_score": row.get("rrf_score", 0.0),
        }
        for row in rows
    ]
