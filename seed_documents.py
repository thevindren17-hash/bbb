"""One-time/occasional bootstrap: embeds sample_docs.py into Cloud SQL so the
bot's vector search has something to retrieve before any real HR policy
documents are uploaded via the admin dashboard. Safe to re-run - skips docs
that already exist (matched by title).
"""

from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import text as sql_text

import vertex_client
from db_client import get_pool
from sample_docs import DOCS


def main():
    pool = get_pool()
    if pool is None:
        raise RuntimeError("Cloud SQL not configured (INSTANCE_CONNECTION_NAME / DB_USER / DB_PASSWORD / DB_NAME).")

    with pool.connect() as conn:
        existing_titles = {
            row[0]
            for row in conn.execute(sql_text("SELECT title FROM documents")).all()
        }

        inserted = 0
        for doc in DOCS:
            if doc["source"] in existing_titles:
                print(f"skip (already seeded): {doc['source']}")
                continue

            embedding = vertex_client.embed(doc["text"])
            if embedding is None:
                print(f"skip (embedding failed): {doc['source']}")
                continue
            embedding_literal = "[" + ",".join(str(v) for v in embedding) + "]"

            document_id = conn.execute(
                sql_text(
                    "INSERT INTO documents (title, filename, lang) "
                    "VALUES (:title, :filename, :lang) RETURNING id"
                ),
                {"title": doc["source"], "filename": f"{doc['id']}.txt", "lang": doc["lang"]},
            ).scalar_one()

            conn.execute(
                sql_text(
                    "INSERT INTO document_chunks (document_id, chunk_index, content, department, embedding) "
                    "VALUES (:document_id, 0, :content, :department, CAST(:embedding AS vector))"
                ),
                {
                    "document_id": document_id,
                    "content": doc["text"],
                    "department": doc.get("department", "hr"),
                    "embedding": embedding_literal,
                },
            )
            conn.commit()

            print(f"seeded: {doc['source']}")
            inserted += 1

    print(f"\nDone. Inserted {inserted} new document(s).")


if __name__ == "__main__":
    main()
