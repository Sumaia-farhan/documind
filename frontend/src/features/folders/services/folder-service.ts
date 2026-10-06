import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, Folder } from "@/types/api";

export async function listFolders(ws: string) {
  return (await apiFetch<ApiResponse<Folder[]>>(`${ws}/folders`)).data;
}

export function createFolder(ws: string, body: { name: string; parentId: string | null }) {
  return apiFetch<ApiResponse<Folder>>(`${ws}/folders`, { method: "POST", body: JSON.stringify(body) });
}

export function updateFolder(ws: string, id: string, body: { name?: string; parentId?: string | null }) {
  return apiFetch<ApiResponse<Folder>>(`${ws}/folders/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export function archiveFolder(ws: string, id: string) {
  return apiFetch<void>(`${ws}/folders/${id}`, { method: "DELETE" });
}
