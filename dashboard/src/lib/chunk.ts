const MAX_CHUNK_WORDS = 400;
const MIN_CHUNK_WORDS = 50;
const OVERLAP_WORDS = 40;

const SECTION_HEADING_RE =
  /^(?:#{1,4}\s|(?:section|clause|part|chapter|article|bahagian|seksyen|fasal)\s+[\d.]+|[\d]+[.)]\s|\([a-z]\)\s)/im;

const PARAGRAPH_BREAK_RE = /\n\s*\n/;

export interface ChunkMeta {
  text: string;
  sectionTitle: string | null;
}

function detectSectionTitle(text: string): string | null {
  const firstLine = text.split("\n")[0].trim();
  if (SECTION_HEADING_RE.test(firstLine)) return firstLine;
  return null;
}

function splitIntoSections(text: string): string[] {
  const lines = text.split("\n");
  const sections: string[] = [];
  let current: string[] = [];

  for (const line of lines) {
    if (SECTION_HEADING_RE.test(line.trim()) && current.length > 0) {
      sections.push(current.join("\n"));
      current = [];
    }
    current.push(line);
  }
  if (current.length > 0) sections.push(current.join("\n"));
  return sections;
}

function splitByParagraphs(text: string): string[] {
  return text.split(PARAGRAPH_BREAK_RE).filter((p) => p.trim().length > 0);
}

function wordCount(text: string): number {
  return text.split(/\s+/).filter(Boolean).length;
}

function forceChunkLong(text: string): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const chunks: string[] = [];
  let start = 0;
  while (start < words.length) {
    const end = Math.min(start + MAX_CHUNK_WORDS, words.length);
    chunks.push(words.slice(start, end).join(" "));
    if (end === words.length) break;
    start = end - OVERLAP_WORDS;
  }
  return chunks;
}

export function chunkText(text: string): string[] {
  const cleaned = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
  if (!cleaned) return [];

  const sections = splitIntoSections(cleaned);
  const chunks: string[] = [];

  for (const section of sections) {
    const paragraphs = splitByParagraphs(section);
    let buffer = "";

    for (const para of paragraphs) {
      const combined = buffer ? buffer + "\n\n" + para : para;

      if (wordCount(combined) > MAX_CHUNK_WORDS) {
        if (buffer) chunks.push(buffer.trim());

        if (wordCount(para) > MAX_CHUNK_WORDS) {
          chunks.push(...forceChunkLong(para));
        } else {
          buffer = para;
        }
      } else {
        buffer = combined;
      }
    }

    if (buffer && wordCount(buffer) >= MIN_CHUNK_WORDS) {
      chunks.push(buffer.trim());
    } else if (buffer && chunks.length > 0) {
      chunks[chunks.length - 1] += "\n\n" + buffer.trim();
    } else if (buffer) {
      chunks.push(buffer.trim());
    }
  }

  return chunks;
}

export function chunkTextWithMeta(text: string): ChunkMeta[] {
  const cleaned = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
  if (!cleaned) return [];

  const sections = splitIntoSections(cleaned);
  const results: ChunkMeta[] = [];

  for (const section of sections) {
    const sectionTitle = detectSectionTitle(section);
    const rawChunks = chunkText(section);
    for (const chunk of rawChunks) {
      results.push({ text: chunk, sectionTitle });
    }
  }

  return results;
}
