import { apiFetch } from "@/lib/api-client";
import type { ApiResponse, Dashboard } from "@/types/api";

export async function getDashboard(ws: string) {
  return (await apiFetch<ApiResponse<Dashboard>>(`${ws}/dashboard`)).data;
}
