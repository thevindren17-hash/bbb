-- 004_vertex_embeddings.sql
-- Switches the embedding column and hybrid_search() from OpenAI's
-- text-embedding-3-small (1536 dims) to Vertex AI's gemini-embedding-001,
-- truncated to 768 dims. Every existing embedding is in the wrong vector
-- space after this runs -- see the note at the bottom, you MUST re-embed.

-- 1. Drop the old 1536-dim column + its index, add the 768-dim one.
DROP INDEX IF EXISTS document_chunks_embedding_idx;
ALTER TABLE document_chunks DROP COLUMN IF EXISTS embedding;
ALTER TABLE document_chunks ADD COLUMN embedding vector(768);
CREATE INDEX document_chunks_embedding_idx
  ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- 2. Recreate hybrid_search() and match_document_chunks() with the new
-- 768-dim signature. Logic is otherwise unchanged from 001d, except an
-- added guard so rows with a NULL embedding (not yet re-embedded) are
-- skipped by vector search instead of erroring.
CREATE OR REPLACE FUNCTION hybrid_search(
  query_embedding vector(768),
  query_text text DEFAULT '',
  match_count int DEFAULT 5,
  filter_department text DEFAULT NULL,
  similarity_threshold float DEFAULT 0.30
)
RETURNS TABLE (
  id uuid,
  document_id uuid,
  chunk_index int,
  content text,
  source text,
  department text,
  similarity float,
  rrf_score float
)
LANGUAGE plpgsql
AS $$
DECLARE
  k constant int := 60;
BEGIN
  RETURN QUERY
  WITH vector_results AS (
    SELECT
      dc.id, dc.document_id, dc.chunk_index, dc.content,
      d.title AS source, dc.department,
      1 - (dc.embedding <=> query_embedding) AS sim,
      ROW_NUMBER() OVER (ORDER BY dc.embedding <=> query_embedding) AS rank_pos
    FROM document_chunks dc
    JOIN documents d ON d.id = dc.document_id
    WHERE (filter_department IS NULL OR dc.department = filter_department)
      AND dc.embedding IS NOT NULL
      AND 1 - (dc.embedding <=> query_embedding) >= similarity_threshold
    ORDER BY dc.embedding <=> query_embedding
    LIMIT match_count * 3
  ),
  fulltext_results AS (
    SELECT
      dc.id, dc.document_id, dc.chunk_index, dc.content,
      d.title AS source, dc.department,
      ts_rank(to_tsvector('english', dc.content), websearch_to_tsquery('english', query_text)) AS ft_rank,
      ROW_NUMBER() OVER (
        ORDER BY ts_rank(to_tsvector('english', dc.content), websearch_to_tsquery('english', query_text)) DESC
      ) AS rank_pos
    FROM document_chunks dc
    JOIN documents d ON d.id = dc.document_id
    WHERE (filter_department IS NULL OR dc.department = filter_department)
      AND query_text != ''
      AND to_tsvector('english', dc.content) @@ websearch_to_tsquery('english', query_text)
    ORDER BY ft_rank DESC
    LIMIT match_count * 3
  ),
  combined AS (
    SELECT
      COALESCE(v.id, f.id) AS id,
      COALESCE(v.document_id, f.document_id) AS document_id,
      COALESCE(v.chunk_index, f.chunk_index) AS chunk_index,
      COALESCE(v.content, f.content) AS content,
      COALESCE(v.source, f.source) AS source,
      COALESCE(v.department, f.department) AS department,
      COALESCE(v.sim, 0.0) AS similarity,
      COALESCE(1.0 / (k + v.rank_pos), 0.0) + COALESCE(1.0 / (k + f.rank_pos), 0.0) AS rrf_score
    FROM vector_results v
    FULL OUTER JOIN fulltext_results f ON v.id = f.id
  )
  SELECT
    combined.id, combined.document_id, combined.chunk_index, combined.content,
    combined.source, combined.department,
    combined.similarity::float, combined.rrf_score::float
  FROM combined
  ORDER BY combined.rrf_score DESC
  LIMIT match_count;
END;
$$;

CREATE OR REPLACE FUNCTION match_document_chunks(
  query_embedding vector(768),
  match_count int DEFAULT 3
)
RETURNS TABLE (
  id uuid, document_id uuid, chunk_index int, content text, source text
)
LANGUAGE sql
AS $$
  SELECT h.id, h.document_id, h.chunk_index, h.content, h.source
  FROM hybrid_search(query_embedding := query_embedding, match_count := match_count) h;
$$;

-- NOTE: every row in document_chunks now has embedding = NULL (the column
-- was dropped and recreated with a new, incompatible dimension). Vector
-- search returns nothing for any row until it's re-embedded. Full-text
-- search still works in the meantime (it doesn't touch the embedding
-- column), so the bot degrades to text-only matching rather than breaking
-- outright. Run reembed_chunks.py (see below) to backfill all 10 existing
-- chunks once vertex_client.py is configured and authenticated.
