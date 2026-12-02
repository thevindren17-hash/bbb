import { DollarSign, FileText, MessageCircleQuestion, MessageCircleX } from "lucide-react";

import { DonutChart } from "@/components/donut-chart";
import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { getPool } from "@/lib/db";

const SOURCE_LABELS: Record<string, string> = {
  chat: "Chat replies",
  embedding_query: "Question search",
  embedding_upload: "Document uploads",
};

const GENERATED_BY_LABELS: Record<string, string> = {
  llm: "Answered (AI)",
  retrieval: "Answered (verbatim)",
  none: "No match",
};

export default async function OverviewPage() {
  const pool = await getPool();

  const since = new Date();
  since.setDate(since.getDate() - 30);

  let documentCount = 0;
  let questionCount = 0;
  let unansweredCount = 0;
  let questionRows: { generated_by: string | null }[] = [];
  let tokenRows: { source: string; total_tokens: number; estimated_cost_usd: number }[] = [];

  if (pool) {
    const [docRes, qRes, unansweredRes, qRowsRes, tokenRowsRes] = await Promise.all([
      pool.query<{ count: string }>("SELECT COUNT(*) FROM documents"),
      pool.query<{ count: string }>("SELECT COUNT(*) FROM questions_log"),
      pool.query<{ count: string }>(
        "SELECT COUNT(*) FROM questions_log WHERE generated_by = 'none'"
      ),
      pool.query<{ generated_by: string | null }>(
        "SELECT generated_by FROM questions_log WHERE created_at >= $1",
        [since.toISOString()]
      ),
      pool.query<{ source: string; total_tokens: number; estimated_cost_usd: number }>(
        "SELECT source, total_tokens, estimated_cost_usd FROM token_usage WHERE created_at >= $1",
        [since.toISOString()]
      ),
    ]);

    documentCount = Number(docRes.rows[0]?.count ?? 0);
    questionCount = Number(qRes.rows[0]?.count ?? 0);
    unansweredCount = Number(unansweredRes.rows[0]?.count ?? 0);
    questionRows = qRowsRes.rows;
    tokenRows = tokenRowsRes.rows;
  }

  const bySource: Record<string, number> = {};
  let monthCost = 0;
  for (const row of tokenRows) {
    bySource[row.source] = (bySource[row.source] ?? 0) + Number(row.total_tokens);
    monthCost += Number(row.estimated_cost_usd);
  }

  const byAnswerSource: Record<string, number> = {};
  for (const row of questionRows) {
    const key = row.generated_by ?? "none";
    byAnswerSource[key] = (byAnswerSource[key] ?? 0) + 1;
  }

  const tokenSourceData = ["chat", "embedding_query", "embedding_upload"].map((key) => ({
    label: SOURCE_LABELS[key],
    value: bySource[key] ?? 0,
  }));

  const answerSourceData = ["llm", "retrieval", "none"].map((key) => ({
    label: GENERATED_BY_LABELS[key],
    value: byAnswerSource[key] ?? 0,
  }));

  return (
    <div className="space-y-8">
      <PageHeader title="Overview" description="Where things stand across the bot and the knowledge base." />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Documents" value={documentCount ?? 0} icon={FileText} />
        <StatCard label="Questions asked" value={questionCount ?? 0} icon={MessageCircleQuestion} />
        <StatCard label="Unanswered" value={unansweredCount ?? 0} icon={MessageCircleX} />
        <StatCard label="Est. cost (30d)" value={`$${monthCost.toFixed(4)}`} icon={DollarSign} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-border bg-surface p-5 shadow-sm">
          <h2 className="mb-4 text-sm font-medium text-foreground-muted">
            Token usage by source (last 30 days)
          </h2>
          <DonutChart data={tokenSourceData} />
        </div>

        <div className="rounded-xl border border-border bg-surface p-5 shadow-sm">
          <h2 className="mb-4 text-sm font-medium text-foreground-muted">
            Answer source (last 30 days)
          </h2>
          <DonutChart data={answerSourceData} />
        </div>
      </div>
    </div>
  );
}
