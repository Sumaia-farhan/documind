import { API_BASE_URL } from "@/config/env";
import { apiFetch, getAccessToken, refreshAccessToken } from "@/lib/api-client";
import { uploadWithProgress } from "@/lib/upload";
import type { ApiResponse, DocumentDetail, DocumentItem, Revision } from "@/types/api";

export type DocumentFilters = { q?: string; folderId?: string; collectionId?: string; type?: string; page?: number };

export async function listDocuments(ws: string, filters: DocumentFilters) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => v !== undefined && v !== "" && params.set(k, String(v)));
  return apiFetch<ApiResponse<DocumentItem[]>>(`${ws}/documents?${params}`);
}

export async function getDocument(ws: string, id: string) {
  return (await apiFetch<ApiResponse<DocumentDetail>>(`${ws}/documents/${id}`)).data;
}

export async function listRevisions(ws: string, id: string) {
  return (await apiFetch<ApiResponse<Revision[]>>(`${ws}/documents/${id}/revisions`)).data;
}

export function uploadDocument(
  ws: string,
  input: { file: File; folderId?: string; visibility: "workspace" | "restricted" },
  onProgress: (pct: number) => void,
) {
  const form = new FormData();
  form.append("file", input.file);
  form.append("visibility", input.visibility);
  if (input.folderId) form.append("folderId", input.folderId);
  return uploadWithProgress<ApiResponse<{ document: DocumentItem }>>(`${ws}/documents`, form, onProgress);
}

export function updateDocument(ws: string, id: string, body: { title?: string; tags?: string[]; folderId?: string | null }) {
  return apiFetch<ApiResponse<DocumentItem>>(`${ws}/documents/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export function archiveDocument(ws: string, id: string) {
  return apiFetch<void>(`${ws}/documents/${id}`, { method: "DELETE" });
}

/** Downloads through the authorised endpoint (needs the bearer token, so not a plain link). */
export async function downloadRevision(ws: string, docId: string, rev: Revision) {
  const get = () =>
    fetch(`${API_BASE_URL}${ws}/documents/${docId}/revisions/${rev.id}/file`, {
      headers: { Authorization: `Bearer ${getAccessToken() ?? ""}` },
      credentials: "include",
    });
  let res = await get();
  if (res.status === 401 && (await refreshAccessToken())) res = await get();
  if (!res.ok) throw new Error("Download failed");
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: rev.originalName });
  a.click();
  URL.revokeObjectURL(url);
}
