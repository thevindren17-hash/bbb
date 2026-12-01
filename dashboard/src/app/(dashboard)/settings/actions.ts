"use server";

import { revalidatePath } from "next/cache";

import { getPool } from "@/lib/db";

export async function updateSystemPrompt(formData: FormData) {
  const value = String(formData.get("system_prompt") ?? "").trim();
  if (!value) throw new Error("System prompt cannot be empty.");

  const department = String(formData.get("department") ?? "general");

  const pool = await getPool();
  if (!pool) throw new Error("Cloud SQL is not configured on the server.");

  await pool.query(
    "INSERT INTO settings (key, department, value, updated_at) VALUES ('system_prompt', $1, $2, now()) " +
      "ON CONFLICT (key, department) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at",
    [department, value]
  );

  revalidatePath("/settings");
}
