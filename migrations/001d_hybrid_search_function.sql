-- Run this FOURTH (last) in Supabase SQL editor

-- Drop old function if exists
DROP FUNCTION IF EXISTS match_document_chunks(vector, int);
DROP FUNCTION IF EXISTS match_document_chunks(vector, int, text);

CREATE OR REPLACE FUNCTION hybrid_search(
  query_embedding vector(1536),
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
      dc.id,
      dc.document_id,
      dc.chunk_index,
      dc.content,
      d.title AS source,
      dc.department,
      1 - (dc.embedding <=> query_embedding) AS sim,
      ROW_NUMBER() OVER (ORDER BY dc.embedding <=> query_embedding) AS rank_pos
    FROM document_chunks dc
    JOIN documents d ON d.id = dc.document_id
    WHERE (filter_department IS NULL OR dc.department = filter_department)
      AND 1 - (dc.embedding <=> query_embedding) >= similarity_threshold
    ORDER BY dc.embedding <=> query_embedding
    LIMIT match_count * 3
  ),
  fulltext_results AS (
    SELECT
      dc.id,
      dc.document_id,
      dc.chunk_index,
      dc.content,
      d.title AS source,
      dc.department,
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
      COALESCE(1.0 / (k + v.rank_pos), 0.0)
        + COALESCE(1.0 / (k + f.rank_pos), 0.0) AS rrf_score
    FROM vector_results v
    FULL OUTER JOIN fulltext_results f ON v.id = f.id
  )
  SELECT
    combined.id,
    combined.document_id,
    combined.chunk_index,
    combined.content,
    combined.source,
    combined.department,
    combined.similarity::float,
    combined.rrf_score::float
  FROM combined
  ORDER BY combined.rrf_score DESC
  LIMIT match_count;
END;
$$;

-- Backwards-compatible wrapper
CREATE OR REPLACE FUNCTION match_document_chunks(
  query_embedding vector(1536),
  match_count int DEFAULT 3
)
RETURNS TABLE (
  id uuid,
  document_id uuid,
  chunk_index int,
  content text,
  source text
)
LANGUAGE sql
AS $$
  SELECT h.id, h.document_id, h.chunk_index, h.content, h.source
  FROM hybrid_search(
    query_embedding := query_embedding,
    match_count := match_count
  ) h;
$$;
