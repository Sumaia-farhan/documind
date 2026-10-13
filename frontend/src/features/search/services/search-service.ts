import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, SearchMode, SearchResult } from "@/types/api";

export type SearchResponse = { results: SearchResult[]; mode: SearchMode; notice: string | null };

export async function search(ws: string, params: { q: string; mode: SearchMode; folderId?: string; collectionId?: string }) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v && qs.set(k, v));
  return (await apiFetch<ApiResponse<SearchResponse>>(`${ws}/search?${qs}`)).data;
}
