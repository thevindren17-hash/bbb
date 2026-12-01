import { GoogleGenAI } from "@google/genai";

// Vertex AI embeddings, matching vertex_client.py exactly: same model,
// truncated to the same 768 dimensions so vectors written here are
// compatible with hybrid_search()'s vector(768) signature.
export const EMBEDDING_MODEL = "gemini-embedding-001";
export const EMBEDDING_DIMENSIONS = 768;

let client: GoogleGenAI | null | undefined;

function getClient(): GoogleGenAI | null {
  if (client !== undefined) return client;

  const project = process.env.GOOGLE_CLOUD_PROJECT;
  const location = process.env.VERTEX_LOCATION ?? "global";
  if (!project) {
    client = null;
    return client;
  }

  client = new GoogleGenAI({ vertexai: true, project, location });
  return client;
}

export async function embedTexts(
  texts: string[]
): Promise<{ embeddings: number[][]; promptTokens: number }> {
  const genai = getClient();
  if (!genai) {
    throw new Error("Vertex AI not configured (GOOGLE_CLOUD_PROJECT missing).");
  }

  const embeddings: number[][] = [];
  for (const text of texts) {
    const response = await genai.models.embedContent({
      model: EMBEDDING_MODEL,
      contents: [text],
      config: { outputDimensionality: EMBEDDING_DIMENSIONS },
    });
    const values = response.embeddings?.[0]?.values;
    if (!values) throw new Error("Vertex AI returned no embedding.");
    embeddings.push(values);
  }

  // Vertex's embedContent response doesn't carry token usage the way
  // OpenAI's does; token tracking for uploads is best-effort here.
  return { embeddings, promptTokens: 0 };
}
