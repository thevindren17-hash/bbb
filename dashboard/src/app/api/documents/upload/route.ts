import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { chunkText } from "@/lib/chunk";
import { getPool } from "@/lib/db";
import { EMBEDDING_MODEL, embedTexts } from "@/lib/embeddings";
import { extractText } from "@/lib/extract";
import { SESSION_COOKIE, verifySessionCookie } from "@/lib/auth";
import { logTokenUsage } from "@/lib/tokenTracking";

// Vercel caps serverless function request bodies at 4.5 MB (platform limit,
// not configurable). Stay under it so uploads fail with a clear message
// instead of a 413 from the platform.
const MAX_FILE_BYTES = 4 * 1024 * 1024;

export async function POST(request: Request) {
  const cookieStore = await cookies();
  const session = await verifySessionCookie(cookieStore.get(SESSION_COOKIE)?.value);
  if (!session) {
    return NextResponse.json({ error: "Not authenticated." }, { status: 401 });
  }

  const pool = await getPool();
  if (!pool) {
    return NextResponse.json(
      { error: "Cloud SQL is not configured on the server." },
      { status: 500 }
    );
  }

  const formData = await request.formData();
  const file = formData.get("file");
  const title = String(formData.get("title") ?? "");
  const lang = String(formData.get("lang") ?? "en");
  const department = String(formData.get("department") ?? "general");

  if (!(file instanceof File) || !title) {
    return NextResponse.json({ error: "Missing file or title." }, { status: 400 });
  }

  if (file.size > MAX_FILE_BYTES) {
    return NextResponse.json(
      { error: `File is too large (${(file.size / 1024 / 1024).toFixed(1)} MB). Max is 4 MB.` },
      { status: 413 }
    );
  }

  let text: string;
  try {
    const buffer = Buffer.from(await file.arrayBuffer());
    text = await extractText(file.name, buffer);
  } catch (err) {
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "Failed to read file." },
      { status: 400 }
    );
  }

  const chunks = chunkText(text);
  if (chunks.length === 0) {
    return NextResponse.json({ error: "No extractable text found in file." }, { status: 400 });
  }

  const client = await pool.connect();
  let documentId: string;
  try {
    const result = await client.query(
      "INSERT INTO documents (title, filename, lang, department) VALUES ($1, $2, $3, $4) RETURNING id",
      [title, file.name, lang, department]
    );
    documentId = result.rows[0].id;
  } catch (err) {
    client.release();
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "Failed to save document." },
      { status: 500 }
    );
  }

  try {
    const { embeddings, promptTokens } = await embedTexts(chunks);

    for (let i = 0; i < chunks.length; i++) {
      const embeddingLiteral = `[${embeddings[i].join(",")}]`;
      await client.query(
        "INSERT INTO document_chunks (document_id, chunk_index, content, department, embedding) " +
          "VALUES ($1, $2, $3, $4, $5::vector)",
        [documentId, i, chunks[i], department, embeddingLiteral]
      );
    }

    await logTokenUsage("embedding_upload", EMBEDDING_MODEL, promptTokens);
  } catch (err) {
    // Roll back the document row so we don't leave an unembedded, unsearchable entry.
    await client.query("DELETE FROM documents WHERE id = $1", [documentId]);
    client.release();
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "Failed to embed document." },
      { status: 500 }
    );
  }

  client.release();
  return NextResponse.json({ id: documentId, chunks: chunks.length });
}
