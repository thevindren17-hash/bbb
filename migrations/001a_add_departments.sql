-- Run this FIRST in Supabase SQL editor

-- 1. Add department column to documents
ALTER TABLE documents
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

-- 2. Add department to document_chunks
ALTER TABLE document_chunks
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

-- 3. Index for department filtering
CREATE INDEX IF NOT EXISTS idx_document_chunks_department
  ON document_chunks(department);

CREATE INDEX IF NOT EXISTS idx_documents_department
  ON documents(department);

-- 4. Add department to questions_log
ALTER TABLE questions_log
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

-- 5. Add department to settings for per-department system prompts
ALTER TABLE settings
  ADD COLUMN IF NOT EXISTS department text NOT NULL DEFAULT 'general';

ALTER TABLE settings DROP CONSTRAINT IF EXISTS settings_key_key;
ALTER TABLE settings ADD CONSTRAINT settings_key_department_key UNIQUE (key, department);

-- 6. Department mappings table
CREATE TABLE IF NOT EXISTS department_mappings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  channel text NOT NULL,
  channel_id text NOT NULL,
  department text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (channel, channel_id)
);

-- 7. Sync department from documents to chunks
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
