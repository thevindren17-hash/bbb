-- Eval framework tables. Run in Supabase SQL editor.

-- 1. Golden test cases: question + expected answer + expected sources
CREATE TABLE IF NOT EXISTS eval_test_cases (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  question text NOT NULL,
  expected_answer text NOT NULL,
  expected_sources text[] NOT NULL DEFAULT '{}',
  department text NOT NULL DEFAULT 'general',
  lang text NOT NULL DEFAULT 'en',
  difficulty text NOT NULL DEFAULT 'normal',
  tags text[] NOT NULL DEFAULT '{}',
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 2. Eval runs: one row per full eval execution
CREATE TABLE IF NOT EXISTS eval_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_name text,
  total_cases int NOT NULL DEFAULT 0,
  passed_cases int NOT NULL DEFAULT 0,
  avg_retrieval_precision float,
  avg_retrieval_recall float,
  avg_faithfulness float,
  avg_relevance float,
  avg_completeness float,
  avg_latency_ms float,
  department text,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3. Eval results: one row per test case per run
CREATE TABLE IF NOT EXISTS eval_results (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
  test_case_id uuid NOT NULL REFERENCES eval_test_cases(id) ON DELETE CASCADE,
  question text NOT NULL,
  generated_answer text NOT NULL,
  expected_answer text NOT NULL,
  retrieved_sources text[] NOT NULL DEFAULT '{}',
  expected_sources text[] NOT NULL DEFAULT '{}',
  retrieval_precision float,
  retrieval_recall float,
  faithfulness_score float,
  relevance_score float,
  completeness_score float,
  citation_accuracy float,
  latency_ms float,
  passed boolean NOT NULL DEFAULT false,
  judge_reasoning text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_eval_results_run_id ON eval_results(run_id);
