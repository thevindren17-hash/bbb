"use server";

import { revalidatePath } from "next/cache";

import { getPool } from "@/lib/db";

export async function deleteDocument(id: string) {
  const pool = await getPool();
  if (!pool) throw new Error("Cloud SQL is not configured on the server.");
  await pool.query("DELETE FROM documents WHERE id = $1", [id]);
  revalidatePath("/documents");
}
