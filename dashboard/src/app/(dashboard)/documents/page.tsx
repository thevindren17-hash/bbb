import { PageHeader } from "@/components/page-header";
import { getPool } from "@/lib/db";

import { DocumentList } from "./document-list";
import { UploadForm } from "./upload-form";

type DocumentRow = {
  id: string;
  title: string;
  filename: string;
  lang: string;
  department: string;
  created_at: string;
  chunk_count: string; // count(*) comes back as a string from pg
};

export default async function DocumentsPage() {
  const pool = await getPool();

  let documents: {
    id: string;
    title: string;
    filename: string;
    lang: string;
    department: string;
    created_at: string;
    chunk_count: number;
  }[] = [];
  let errorMessage: string | null = null;

  if (!pool) {
    errorMessage = "Cloud SQL is not configured on the server.";
  } else {
    try {
      const { rows } = await pool.query<DocumentRow>(
        "SELECT d.id, d.title, d.filename, d.lang, d.department, d.created_at, " +
          "COUNT(dc.id) AS chunk_count " +
          "FROM documents d LEFT JOIN document_chunks dc ON dc.document_id = d.id " +
          "GROUP BY d.id ORDER BY d.created_at DESC"
      );
      documents = rows.map((doc) => ({
        ...doc,
        department: doc.department ?? "general",
        chunk_count: Number(doc.chunk_count),
      }));
    } catch (err) {
      errorMessage = err instanceof Error ? err.message : "Failed to load documents.";
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Documents"
        description="Upload documents for any department. They are chunked, embedded, and made searchable by the bot automatically."
      />

      <UploadForm />

      {errorMessage && <p className="text-sm text-red-600">{errorMessage}</p>}
      <DocumentList documents={documents} />
    </div>
  );
}
