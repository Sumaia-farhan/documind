import type { Locator } from "@/types/api";

const NAMES = { page: ["page", "pages"], paragraph: ["block", "blocks"], line: ["line", "lines"] } as const;

/** "page 3", "lines 4–9", "block 2" — never a fabricated page number for DOCX or TXT. */
export function describeLocator(l: Locator): string {
  const [one, many] = NAMES[l.kind];
  return l.start === l.end ? `${one} ${l.start}` : `${many} ${l.start}–${l.end}`;
}

/** Link to the exact source passage in the document viewer. */
export function sourceHref(c: { documentId: string; revisionId: string; chunkId: string; locator: Locator }): string {
  const params = new URLSearchParams({ rev: c.revisionId, chunk: c.chunkId });
  if (c.locator.kind === "page") params.set("page", String(c.locator.start));
  return `/documents/${c.documentId}?${params}`;
}
