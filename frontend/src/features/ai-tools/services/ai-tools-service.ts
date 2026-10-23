import { API_BASE_URL } from "@/config/env";
import { apiFetch, getAccessToken, refreshAccessToken } from "@/lib/api-client";
import type { ApiResponse, Artifact, ArtifactSummary, ArtifactType, DocumentItem, ExtractionPreset, Usage } from "@/types/api";

type Queued = { artifactId: string; jobId: string };
type Source = { documentId: string; revisionId?: string };

const post = async (ws: string, path: string, body: object) =>
  (await apiFetch<ApiResponse<Queued>>(`${ws}/ai/${path}`, {
    method: "POST",
    body: JSON.stringify({ ...body, requestId: crypto.randomUUID() }),
  })).data;

export const summarize = (ws: string, source: Source, mode: "short" | "detailed") => post(ws, "summarize", { ...source, mode });
export const compare = (ws: string, left: Source, right: Source, focus?: string) =>
  post(ws, "compare", { left, right, focus: focus || null });
export const extract = (ws: string, source: Source, preset: ExtractionPreset) => post(ws, "extract", { ...source, preset });

export async function listArtifacts(ws: string, type?: ArtifactType) {
  return (await apiFetch<ApiResponse<ArtifactSummary[]>>(`${ws}/ai/artifacts${type ? `?type=${type}` : ""}`)).data;
}

export async function getArtifact(ws: string, id: string) {
  return (await apiFetch<ApiResponse<Artifact>>(`${ws}/ai/artifacts/${id}`)).data;
}

export function archiveArtifact(ws: string, id: string) {
  return apiFetch<void>(`${ws}/ai/artifacts/${id}`, { method: "DELETE" });
}

export async function getUsage(ws: string) {
  return (await apiFetch<ApiResponse<Usage>>(`${ws}/ai/usage`)).data;
}

/** Documents that finished processing, for the workflow pickers. */
export async function listReadyDocuments(ws: string) {
  const res = await apiFetch<ApiResponse<DocumentItem[]>>(`${ws}/documents?limit=100`);
  return res.data.filter((d) => d.activeRevisionId);
}

/** Downloads the export with the in-memory token (the server re-checks access at download time). */
export async function downloadExport(ws: string, id: string) {
  const get = () =>
    fetch(`${API_BASE_URL}${ws}/ai/artifacts/${id}/export`, {
      headers: { Authorization: `Bearer ${getAccessToken() ?? ""}` },
      credentials: "include",
    });
  let res = await get();
  if (res.status === 401 && (await refreshAccessToken())) res = await get();
  if (!res.ok) throw new Error("Export failed");
  const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? "documind-export";
  const url = URL.createObjectURL(await res.blob());
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}
