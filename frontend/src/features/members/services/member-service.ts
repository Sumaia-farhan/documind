import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, Member, Workspace } from "@/types/api";

export async function listMembers(ws: string) {
  return (await apiFetch<ApiResponse<Member[]>>(`${ws}/members`)).data;
}

export async function inviteMember(ws: string, body: { email: string; role: "editor" | "viewer" }) {
  return (await apiFetch<ApiResponse<{ token: string; email: string; expiresAt: string }>>(`${ws}/invitations`, {
    method: "POST",
    body: JSON.stringify(body),
  })).data;
}

export function changeRole(ws: string, userId: string, role: "editor" | "viewer") {
  return apiFetch<void>(`${ws}/members/${userId}`, { method: "PATCH", body: JSON.stringify({ role }) });
}

export function removeMember(ws: string, userId: string) {
  return apiFetch<void>(`${ws}/members/${userId}`, { method: "DELETE" });
}

export async function acceptInvitation(token: string) {
  return (await apiFetch<ApiResponse<Workspace>>("/invitations/accept", { method: "POST", body: JSON.stringify({ token }) })).data;
}
