"""One-off backfill: re-embeds every document_chunks row whose embedding is
NULL, using Vertex AI's gemini-embedding-001 (768 dims) instead of the old
OpenAI embeddings. Needed once after running migrations/004_vertex_embeddings.sql,
which drops and recreates the embedding column (incompatible dimensions,
can't just convert the old values).

Run from anywhere with both Cloud SQL and Vertex AI access configured
(see the required env vars below) - e.g. Cloud Shell, with DB_IP_TYPE=PUBLIC
and the instance's public IP temporarily re-enabled, same as earlier
one-off admin steps in this setup.

Required env vars:
  INSTANCE_CONNECTION_NAME  e.g. smg-rag-prod:asia-southeast1:smg-pg
  DB_USER, DB_PASSWORD, DB_NAME
  DB_IP_TYPE=PUBLIC          (only needed when running from outside the VPC)
  GOOGLE_CLOUD_PROJECT
  VERTEX_LOCATION            (defaults to asia-southeast1)
"""

import logging

from dotenv import load_dotenv
from sqlalchemy import text as sql_text

import vertex_client
from db_client import get_pool

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    pool = get_pool()
    if pool is None:
        print("DB not configured - check INSTANCE_CONNECTION_NAME/DB_USER/DB_PASSWORD/DB_NAME.")
        return

    with pool.connect() as conn:
        rows = conn.execute(
            sql_text("SELECT id, content FROM document_chunks WHERE embedding IS NULL")
        ).mappings().all()

        print(f"Found {len(rows)} chunk(s) needing embeddings.")

        for i, row in enumerate(rows, start=1):
            embedding = vertex_client.embed(row["content"])
            if embedding is None:
                print(f"  [{i}/{len(rows)}] FAILED to embed chunk {row['id']} - skipping.")
                continue

            embedding_literal = "[" + ",".join(str(v) for v in embedding) + "]"
            conn.execute(
                sql_text("UPDATE document_chunks SET embedding = CAST(:embedding AS vector) WHERE id = :id"),
                {"embedding": embedding_literal, "id": row["id"]},
            )
            conn.commit()
            print(f"  [{i}/{len(rows)}] embedded chunk {row['id']}")

    print("Done. Verify with: SELECT count(*) FROM document_chunks WHERE embedding IS NOT NULL;")


if __name__ == "__main__":
    main()
