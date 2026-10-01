"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { getMe, login as loginRequest, logout as logoutRequest, type LoginInput } from "@/features/auth";
import { refreshAccessToken } from "@/lib/api-client";
import type { Me } from "@/types/api";

type Status = "loading" | "authenticated" | "unauthenticated";
type AuthState = {
  user: Me | null;
  status: Status;
  login: (input: LoginInput) => Promise<void>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  const reload = useCallback(async () => {
    try {
      setUser(await getMe());
      setStatus("authenticated");
    } catch {
      setUser(null);
      setStatus("unauthenticated");
    }
  }, []);

  useEffect(() => {
    // Restore the session from the refresh cookie on first load.
    refreshAccessToken().then((ok) => (ok ? reload() : setStatus("unauthenticated")));
  }, [reload]);

  const login = useCallback(
    async (input: LoginInput) => {
      await loginRequest(input);
      await reload();
    },
    [reload],
  );

  const logout = useCallback(async () => {
    await logoutRequest();
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  return <AuthContext.Provider value={{ user, status, login, logout, reload }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
