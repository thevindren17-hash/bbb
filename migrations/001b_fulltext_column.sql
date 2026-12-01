-- Run this SECOND in Supabase SQL editor
-- On free tier we SKIP the stored tsvector column (needs too much memory).
-- Full-text search is computed at query time instead — works fine for
-- small-to-medium document sets. Add the stored column later when on Pro.

-- Nothing to run here. Move on to 001d_hybrid_search_function.sql
SELECT 'Full-text column skipped (free tier memory limit). Proceeding without it.' AS status;
