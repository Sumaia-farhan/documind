import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, Collection } from "@/types/api";

export async function listCollections(ws: string) {
  return (await apiFetch<ApiResponse<Collection[]>>(`${ws}/collections`)).data;
}

export function createCollection(ws: string, name: string) {
  return apiFetch<ApiResponse<Collection>>(`${ws}/collections`, { method: "POST", body: JSON.stringify({ name }) });
}

export function updateCollection(ws: string, id: string, body: { addDocumentIds?: string[]; removeDocumentIds?: string[] }) {
  return apiFetch<ApiResponse<Collection>>(`${ws}/collections/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export function archiveCollection(ws: string, id: string) {
  return apiFetch<void>(`${ws}/collections/${id}`, { method: "DELETE" });
}
