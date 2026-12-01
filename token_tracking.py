"""Logs Vertex AI token usage to Cloud SQL so the dashboard's Usage page can
show daily/weekly/monthly consumption and estimated cost. Best-effort - a
logging failure never breaks the caller.
"""

import logging

from sqlalchemy import text as sql_text

from db_client import get_pool

logger = logging.getLogger(__name__)

# USD per 1M tokens. Add a model here when you switch models, otherwise its
# cost shows as $0 (tokens still get counted).
PRICING = {
    "gpt-4o-mini": {"prompt": 0.15, "completion": 0.60},
    "gemini-embedding-001": {"prompt": 0.15, "completion": 0.0},
}


def _estimate_cost(model, prompt_tokens, completion_tokens):
    rates = PRICING.get(model)
    if not rates:
        return 0.0
    return (prompt_tokens / 1_000_000) * rates["prompt"] + (
        completion_tokens / 1_000_000
    ) * rates["completion"]


def log_usage(source, model, prompt_tokens, completion_tokens=0):
    pool = get_pool()
    if pool is None:
        return
    try:
        total_tokens = prompt_tokens + completion_tokens
        with pool.connect() as conn:
            conn.execute(
                sql_text(
                    "INSERT INTO token_usage "
                    "(source, model, prompt_tokens, completion_tokens, total_tokens, estimated_cost_usd) "
                    "VALUES (:source, :model, :prompt_tokens, :completion_tokens, :total_tokens, :cost)"
                ),
                {
                    "source": source,
                    "model": model,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": total_tokens,
                    "cost": _estimate_cost(model, prompt_tokens, completion_tokens),
                },
            )
            conn.commit()
    except Exception:
        logger.exception("Failed to log token usage to Cloud SQL.")
