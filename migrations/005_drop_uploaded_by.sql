-- 005_drop_uploaded_by.sql
-- The dashboard no longer uses Supabase Auth (see auth.ts) -- there's no
-- more per-user id to attach to an upload, just one shared admin session.
-- documents.uploaded_by referenced Supabase's auth.users(id), which was
-- never dumped into Cloud SQL (it's Supabase's own internal schema), so any
-- FK constraint here is already dangling. Drop the column outright.

ALTER TABLE documents DROP COLUMN IF EXISTS uploaded_by;
