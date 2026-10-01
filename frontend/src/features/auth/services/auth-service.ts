import { apiFetch, setAccessToken } from "@/lib/api-client";
import type { ApiResponse, Me, User } from "@/types/api";
import type { LoginInput, RegisterInput } from "../schemas";

type TokenBody = { accessToken: string; tokenType: "bearer"; expiresIn: number };

export async function login(input: LoginInput) {
  const res = await apiFetch<ApiResponse<TokenBody>>("/auth/login", { method: "POST", body: JSON.stringify(input) }, false);
  setAccessToken(res.data.accessToken);
}

export function register(input: RegisterInput) {
  return apiFetch<ApiResponse<User>>("/auth/register", { method: "POST", body: JSON.stringify(input) }, false);
}

export async function logout() {
  try {
    await apiFetch<void>("/auth/logout", { method: "POST" }, false);
  } finally {
    setAccessToken(null);
  }
}

export async function getMe() {
  return (await apiFetch<ApiResponse<Me>>("/users/me")).data;
}
