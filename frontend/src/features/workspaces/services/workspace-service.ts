import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, Workspace } from "@/types/api";
import type { WorkspaceInput } from "../schemas";

export async function listWorkspaces() {
  return (await apiFetch<ApiResponse<Workspace[]>>("/workspaces")).data;
}

export async function createWorkspace(input: WorkspaceInput) {
  return (await apiFetch<ApiResponse<Workspace>>("/workspaces", { method: "POST", body: JSON.stringify(input) })).data;
}

export async function updateWorkspace(id: string, body: { name?: string; aiEnabled?: boolean; dailyAiLimit?: number }) {
  return (await apiFetch<ApiResponse<Workspace>>(`/workspaces/${id}`, { method: "PATCH", body: JSON.stringify(body) })).data;
}
