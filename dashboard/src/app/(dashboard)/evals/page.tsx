import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { getPool } from "@/lib/db";
import { Activity, CheckCircle, Clock, Target } from "lucide-react";

type EvalRun = {
  id: string;
  run_name: string | null;
  total_cases: number;
  passed_cases: number;
  avg_retrieval_precision: number | null;
  avg_retrieval_recall: number | null;
  avg_faithfulness: number | null;
  avg_relevance: number | null;
  avg_completeness: number | null;
  avg_latency_ms: number | null;
  department: string | null;
  created_at: string;
};

type EvalResult = {
  id: string;
  question: string;
  generated_answer: string;
  expected_answer: string;
  retrieval_precision: number | null;
  retrieval_recall: number | null;
  faithfulness_score: number | null;
  relevance_score: number | null;
  completeness_score: number | null;
  latency_ms: number | null;
  passed: boolean;
  judge_reasoning: string | null;
};

function ScoreBar({ value, label }: { value: number | null; label: string }) {
  const pct = (value ?? 0) * 100;
  const color = pct >= 80 ? "bg-green-500" : pct >= 60 ? "bg-yellow-500" : "bg-red-500";
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-foreground-muted">{label}</span>
        <span className="font-medium tabular-nums">{pct.toFixed(0)}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-surface-muted">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default async function EvalsPage() {
  const pool = await getPool();

  const runsResult = pool
    ? await pool.query<EvalRun>(
        "SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 10"
      )
    : null;
  const runs = runsResult?.rows ?? [];

  const latestRun = runs[0];

  let latestResults: EvalResult[] = [];
  if (latestRun && pool) {
    const { rows } = await pool.query<EvalResult>(
      "SELECT * FROM eval_results WHERE run_id = $1 ORDER BY passed ASC",
      [latestRun.id]
    );
    latestResults = rows;
  }

  const passRate = latestRun && latestRun.total_cases > 0
    ? ((latestRun.passed_cases / latestRun.total_cases) * 100).toFixed(0) + "%"
    : "—";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Evals"
        description="RAG quality evaluation results. Run eval_runner.py to generate new results."
      />

      {!latestRun ? (
        <div className="rounded-xl border border-dashed border-border px-5 py-8 text-center text-sm text-foreground-muted">
          No eval runs yet. Run <code className="rounded bg-surface-muted px-1.5 py-0.5">python eval_runner.py</code> to start.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Pass rate" value={passRate} icon={CheckCircle} />
            <StatCard label="Test cases" value={latestRun.total_cases} icon={Target} />
            <StatCard label="Avg latency" value={`${(latestRun.avg_latency_ms ?? 0).toFixed(0)}ms`} icon={Clock} />
            <StatCard label="Eval runs" value={runs?.length ?? 0} icon={Activity} />
          </div>

          <div className="rounded-xl border border-border bg-surface p-5 shadow-sm">
            <h2 className="mb-4 text-sm font-medium text-foreground-muted">
              Latest run: {latestRun.run_name ?? "unnamed"} — {new Date(latestRun.created_at).toLocaleString()}
            </h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <ScoreBar value={latestRun.avg_retrieval_precision} label="Retrieval Precision" />
              <ScoreBar value={latestRun.avg_retrieval_recall} label="Retrieval Recall" />
              <ScoreBar value={latestRun.avg_faithfulness} label="Faithfulness" />
              <ScoreBar value={latestRun.avg_relevance} label="Relevance" />
              <ScoreBar value={latestRun.avg_completeness} label="Completeness" />
            </div>
          </div>

          <div className="overflow-hidden rounded-xl border border-border bg-surface shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border bg-surface-muted text-foreground-muted">
                <tr>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Question</th>
                  <th className="px-4 py-3 font-medium">Faith.</th>
                  <th className="px-4 py-3 font-medium">Relev.</th>
                  <th className="px-4 py-3 font-medium">Compl.</th>
                  <th className="px-4 py-3 font-medium">Latency</th>
                </tr>
              </thead>
              <tbody>
                {latestResults.map((r) => (
                  <tr key={r.id} className="border-b border-border last:border-0">
                    <td className="px-4 py-3">
                      <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                        r.passed
                          ? "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400"
                          : "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400"
                      }`}>
                        {r.passed ? "PASS" : "FAIL"}
                      </span>
                    </td>
                    <td className="max-w-xs truncate px-4 py-3" title={r.question}>{r.question}</td>
                    <td className="px-4 py-3 tabular-nums">{((r.faithfulness_score ?? 0) * 100).toFixed(0)}%</td>
                    <td className="px-4 py-3 tabular-nums">{((r.relevance_score ?? 0) * 100).toFixed(0)}%</td>
                    <td className="px-4 py-3 tabular-nums">{((r.completeness_score ?? 0) * 100).toFixed(0)}%</td>
                    <td className="px-4 py-3 tabular-nums text-foreground-muted">{(r.latency_ms ?? 0).toFixed(0)}ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {(runs?.length ?? 0) > 1 && (
            <div className="overflow-hidden rounded-xl border border-border bg-surface shadow-sm">
              <h2 className="border-b border-border px-4 py-3 text-sm font-medium text-foreground-muted">
                Run history
              </h2>
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-surface-muted text-foreground-muted">
                  <tr>
                    <th className="px-4 py-3 font-medium">Run</th>
                    <th className="px-4 py-3 font-medium">Pass rate</th>
                    <th className="px-4 py-3 font-medium">Faithfulness</th>
                    <th className="px-4 py-3 font-medium">Relevance</th>
                    <th className="px-4 py-3 font-medium">Latency</th>
                    <th className="px-4 py-3 font-medium">Date</th>
                  </tr>
                </thead>
                <tbody>
                  {runs?.map((run) => (
                    <tr key={run.id} className="border-b border-border last:border-0">
                      <td className="px-4 py-3 font-medium">{run.run_name ?? "—"}</td>
                      <td className="px-4 py-3 tabular-nums">
                        {run.total_cases > 0 ? `${((run.passed_cases / run.total_cases) * 100).toFixed(0)}%` : "—"}
                      </td>
                      <td className="px-4 py-3 tabular-nums">{((run.avg_faithfulness ?? 0) * 100).toFixed(0)}%</td>
                      <td className="px-4 py-3 tabular-nums">{((run.avg_relevance ?? 0) * 100).toFixed(0)}%</td>
                      <td className="px-4 py-3 tabular-nums text-foreground-muted">{(run.avg_latency_ms ?? 0).toFixed(0)}ms</td>
                      <td className="px-4 py-3 text-foreground-muted">{new Date(run.created_at).toLocaleDateString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
