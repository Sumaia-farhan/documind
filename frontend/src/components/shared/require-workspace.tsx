"use client";

import Link from "next/link";
import { useWorkspacePath } from "@/providers/workspace-provider";

/** Renders children with the current workspace path, or a prompt to create a workspace first. */
export function RequireWorkspace({ children }: { children: (ws: string) => React.ReactNode }) {
  const ws = useWorkspacePath();
  if (!ws) {
    return (
      <p className="text-sm text-slate-600">
        Create a workspace first on the{" "}
        <Link href="/workspaces" className="text-indigo-600 hover:underline">
          Workspaces
        </Link>{" "}
        page.
      </p>
    );
  }
  return <>{children(ws)}</>;
}
