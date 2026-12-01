-- Migration: Add department support + hybrid search (vector + full-text)
-- Run this against your Supabase SQL editor.

-- 1. Add department column to documents
ALTER TABLE documents
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

-- 2. Add department + full-text search column to document_chunks
ALTER TABLE document_chunks
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general',
  ADD COLUMN IF NOT EXISTS fts tsvector
    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;

-- 3. Index for full-text search
CREATE INDEX IF NOT EXISTS idx_document_chunks_fts
  ON document_chunks USING gin(fts);

-- 4. Index for department filtering
CREATE INDEX IF NOT EXISTS idx_document_chunks_department
  ON document_chunks(department);

CREATE INDEX IF NOT EXISTS idx_documents_department
  ON documents(department);

-- 5. Propagate department from documents to chunks on insert/update
CREATE OR REPLACE FUNCTION sync_chunk_department()
RETURNS trigger AS $$
BEGIN
  UPDATE document_chunks
    SET department = NEW.department
    WHERE document_id = NEW.id;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_chunk_department ON documents;
CREATE TRIGGER trg_sync_chunk_department
  AFTER UPDATE OF department ON documents
  FOR EACH ROW
  EXECUTE FUNCTION sync_chunk_department();

-- 6. Replace the old match_document_chunks with a hybrid search function
-- that does vector + full-text with Reciprocal Rank Fusion (RRF)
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
  k constant int := 60; -- RRF constant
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
      ts_rank(dc.fts, websearch_to_tsquery('english', query_text)) AS ft_rank,
      ROW_NUMBER() OVER (
        ORDER BY ts_rank(dc.fts, websearch_to_tsquery('english', query_text)) DESC
      ) AS rank_pos
    FROM document_chunks dc
    JOIN documents d ON d.id = dc.document_id
    WHERE (filter_department IS NULL OR dc.department = filter_department)
      AND query_text != ''
      AND dc.fts @@ websearch_to_tsquery('english', query_text)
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
      -- RRF: combine ranks from both sources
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

-- 7. Keep the old function name working as a thin wrapper (backwards compat)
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

-- 8. Add department to settings table for per-department system prompts
-- settings table already has key/value; we add department scope
ALTER TABLE settings
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

-- Make the unique constraint include department so each department can have its own prompt
ALTER TABLE settings DROP CONSTRAINT IF EXISTS settings_key_key;
ALTER TABLE settings ADD CONSTRAINT settings_key_department_key UNIQUE (key, department);

-- 9. Add department to questions_log for analytics
ALTER TABLE questions_log
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

-- 10. Department mappings: map a Telegram group or WhatsApp number to a department
CREATE TABLE IF NOT EXISTS department_mappings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  channel text NOT NULL,          -- 'telegram' or 'whatsapp'
  channel_id text NOT NULL,       -- Telegram chat_id or WhatsApp phone number
  department text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (channel, channel_id)
);
