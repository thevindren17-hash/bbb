import { PageHeader } from "@/components/page-header";
import { getPool } from "@/lib/db";

import { PromptForm } from "./prompt-form";

const DEFAULT_SYSTEM_PROMPT =
  "You are a knowledgeable assistant for {company}'s {department} department. " +
  "Answer the question using ONLY the context provided below. If the context " +
  "does not contain enough information to answer, say so clearly and suggest " +
  "the employee contact the relevant department directly - do not make anything " +
  "up. Always cite the source document/clause for each fact you state. Reply " +
  "in the same language as the question.";

const DEPARTMENTS = ["general", "hr", "engineering", "finance", "legal", "operations", "sales", "marketing"] as const;

export default async function SettingsPage() {
  const pool = await getPool();
  const result = pool
    ? await pool.query<{ value: string; department: string | null }>(
        "SELECT value, department FROM settings WHERE key = 'system_prompt'"
      )
    : null;

  const promptsByDept: Record<string, string> = {};
  for (const row of result?.rows ?? []) {
    promptsByDept[row.department ?? "general"] = row.value;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Configure system prompts per department. Each department can have its own personality and instructions."
      />

      {DEPARTMENTS.map((dept) => (
        <div key={dept} className="max-w-2xl space-y-3 rounded-xl border border-border bg-surface p-5 shadow-sm">
          <h2 className="text-sm font-medium capitalize">
            {dept === "general" ? "General (default)" : dept} — System prompt
          </h2>
          <PromptForm
            department={dept}
            initialValue={promptsByDept[dept] ?? DEFAULT_SYSTEM_PROMPT}
          />
        </div>
      ))}
    </div>
  );
}
