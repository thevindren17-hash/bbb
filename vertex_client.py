"""Shared Vertex AI client for embeddings + generation. Replaces direct
OpenAI calls in vector_retrieval.py and answer_engine.py.

Every caller treats a missing/failed client as "not configured" and falls
back to local, $0-cost behavior - same contract OpenAI had.
"""

import logging
import os

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768  # truncated via output_dimensionality - keeps the
# pgvector column under pgvector's 2000-dim HNSW/IVFFlat index limit
GENERATION_MODEL = os.environ.get("GEMINI_MODEL", "gpt-4o-mini")

_vertex_client = None
_vertex_attempted = False
_openai_client = None
_openai_attempted = False


def get_client():
    """Vertex AI client (project/location-based). Confirmed working for
    embeddings under the GCP trial credit - embed() always uses this one."""
    global _vertex_client, _vertex_attempted
    if _vertex_attempted:
        return _vertex_client
    _vertex_attempted = True

    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    location = os.environ.get("VERTEX_LOCATION", "global")
    if not project:
        return None

    try:
        from google import genai

        _vertex_client = genai.Client(vertexai=True, project=project, location=location)
    except ImportError:
        logger.warning("google-genai package not installed; Vertex AI features disabled.")
    except Exception:
        logger.exception("Failed to create Vertex AI client; Vertex AI features disabled.")

    return _vertex_client


def get_openai_client():
    """OpenAI client for generation. Used when OPENAI_API_KEY is set."""
    global _openai_client, _openai_attempted
    if _openai_attempted:
        return _openai_client
    _openai_attempted = True

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
        _openai_client = OpenAI(api_key=api_key)
    except ImportError:
        logger.warning("openai package not installed; OpenAI generation disabled.")
    except Exception:
        logger.exception("Failed to create OpenAI client.")
    return _openai_client


def embed(text: str):
    """Return a 768-dim embedding vector for text, or None if unavailable."""
    client = get_client()
    if client is None:
        return None
    try:
        response = client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=[text],
            config={"output_dimensionality": EMBEDDING_DIMENSIONS},
        )
        return list(response.embeddings[0].values)
    except Exception:
        logger.exception("Vertex AI embedding failed.")
        return None


def generate(system_prompt: str, user_prompt: str):
    """Return (answer_text, usage) or (None, None) if unavailable. usage is
    {"prompt_tokens": int, "completion_tokens": int} when the API returns it."""
    client = get_openai_client()
    if client is None:
        return None, None
    try:
        response = client.chat.completions.create(
            model=GENERATION_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        usage = None
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
            }
        return response.choices[0].message.content.strip(), usage
    except Exception:
        logger.exception("OpenAI generation failed.")
        return None, None
