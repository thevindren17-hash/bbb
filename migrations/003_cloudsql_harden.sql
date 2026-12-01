-- 003_cloudsql_harden.sql
-- One-time cleanup after moving from Supabase to Cloud SQL. Safe to run
-- more than once -- every statement here is idempotent.

-- 1. Disable Row Level Security on every app table.
--
-- Supabase turns RLS on by default so its PostgREST API can enforce
-- per-request access using JWT roles (anon / authenticated). We don't use
-- PostgREST or Supabase Auth anymore: access control now lives in
-- IAM/IAP (who can reach the dashboard at all) and in department
-- filtering inside the application code (vector_retrieval.py,
-- answer_engine.py). With RLS left on and no policies defined, a
-- non-superuser connection -- i.e. app_user, which is what the running
-- app actually uses -- sees zero rows from these tables. No error, just
-- empty results everywhere. This is the fix.
ALTER TABLE documents            DISABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks      DISABLE ROW LEVEL SECURITY;
ALTER TABLE settings             DISABLE ROW LEVEL SECURITY;
ALTER TABLE questions_log        DISABLE ROW LEVEL SECURITY;
ALTER TABLE department_mappings DISABLE ROW LEVEL SECURITY;
ALTER TABLE eval_test_cases      DISABLE ROW LEVEL SECURITY;
ALTER TABLE eval_runs            DISABLE ROW LEVEL SECURITY;
ALTER TABLE eval_results         DISABLE ROW LEVEL SECURITY;
ALTER TABLE token_usage          DISABLE ROW LEVEL SECURITY;

-- 2. Give app_user exactly the access the running app needs -- not
-- superuser, which is what we've been testing with so far and should
-- never be what bot.py / the dashboard actually connects as.
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO app_user;

-- 3. Optional, not required at your current scale (10 chunks): upgrade
-- full-text search from "recompute on every query" to a real stored,
-- indexed column. Harmless to leave commented out for now -- worth doing
-- once you have hundreds/thousands of chunks and query speed starts to
-- matter. If you do apply this, also change hybrid_search() to read
-- dc.fts instead of to_tsvector('english', dc.content) so the index
-- actually gets used.
--
-- ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS fts tsvector
--   GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;
-- CREATE INDEX IF NOT EXISTS idx_document_chunks_fts
--   ON document_chunks USING gin(fts);
