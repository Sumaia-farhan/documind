import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, ChatAnswer, Conversation, Message } from "@/types/api";

export async function listConversations(ws: string) {
  return (await apiFetch<ApiResponse<Conversation[]>>(`${ws}/conversations`)).data;
}

export async function createConversation(ws: string, scope: { documentIds?: string[]; collectionId?: string }) {
  return (await apiFetch<ApiResponse<Conversation>>(`${ws}/conversations`, { method: "POST", body: JSON.stringify({ scope }) })).data;
}

export function archiveConversation(ws: string, id: string) {
  return apiFetch<void>(`${ws}/conversations/${id}`, { method: "DELETE" });
}

export async function listMessages(ws: string, id: string) {
  return (await apiFetch<ApiResponse<Message[]>>(`${ws}/conversations/${id}/messages`)).data;
}

export async function askAssistant(ws: string, body: { conversationId: string; message: string; requestId: string }) {
  return (await apiFetch<ApiResponse<ChatAnswer>>(`${ws}/ai/chat`, { method: "POST", body: JSON.stringify(body) })).data;
}

export async function askResearch(ws: string, body: { conversationId: string; question: string; requestId: string }) {
  return (await apiFetch<ApiResponse<ChatAnswer>>(`${ws}/ai/research`, { method: "POST", body: JSON.stringify(body) })).data;
}
