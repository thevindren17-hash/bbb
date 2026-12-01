import { getPool } from "@/lib/db";

// USD per 1M tokens. Mirrors token_tracking.py's PRICING table - keep both
// in sync when switching models.
const PRICING: Record<string, { prompt: number; completion: number }> = {
  "gpt-4o-mini": { prompt: 0.15, completion: 0.6 },
  "gpt-5.4-nano": { prompt: 0.2, completion: 1.25 },
  "gemini-embedding-001": { prompt: 0.15, completion: 0 },
};

function estimateCost(model: string, promptTokens: number, completionTokens: number) {
  const rates = PRICING[model];
  if (!rates) return 0;
  return (promptTokens / 1_000_000) * rates.prompt + (completionTokens / 1_000_000) * rates.completion;
}

export async function logTokenUsage(
  source: "chat" | "embedding_query" | "embedding_upload",
  model: string,
  promptTokens: number,
  completionTokens = 0
) {
  try {
    const pool = await getPool();
    if (!pool) return;
    await pool.query(
      "INSERT INTO token_usage (source, model, prompt_tokens, completion_tokens, total_tokens, estimated_cost_usd) " +
        "VALUES ($1, $2, $3, $4, $5, $6)",
      [
        source,
        model,
        promptTokens,
        completionTokens,
        promptTokens + completionTokens,
        estimateCost(model, promptTokens, completionTokens),
      ]
    );
  } catch {
    // Best-effort - never break the caller over a logging failure.
  }
}
