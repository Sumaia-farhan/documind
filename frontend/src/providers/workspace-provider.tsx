"use client";

import { createContext, useContext, useEffect, useState } from "react";
import type { Workspace } from "@/types/api";
import { useAuth } from "./auth-provider";

const STORAGE_KEY = "documind.workspaceId";

type WorkspaceState = { workspace: Workspace | null; workspaces: Workspace[]; select: (id: string) => void };

const WorkspaceContext = createContext<WorkspaceState | null>(null);

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const workspaces = user?.workspaces ?? [];
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    setSelectedId(localStorage.getItem(STORAGE_KEY));
  }, []);

  const workspace = workspaces.find((w) => w.id === selectedId) ?? workspaces[0] ?? null;

  const select = (id: string) => {
    localStorage.setItem(STORAGE_KEY, id);
    setSelectedId(id);
  };

  return <WorkspaceContext.Provider value={{ workspace, workspaces, select }}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}

/** The current workspace's API prefix, e.g. /workspaces/abc. */
export function useWorkspacePath(): string | null {
  const { workspace } = useWorkspace();
  return workspace ? `/workspaces/${workspace.id}` : null;
}
