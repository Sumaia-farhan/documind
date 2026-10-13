"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { AppSidebar } from "@/components/layouts/app-sidebar";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/providers/auth-provider";
import { WorkspaceProvider } from "@/providers/workspace-provider";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { status, user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    // Remember where the user was going (e.g. an invite link) so login can send them back.
    if (status === "unauthenticated") router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [status, router, pathname]);

  if (status !== "authenticated" || !user) {
    return <p className="p-10 text-center text-sm text-slate-500" role="status">Loading…</p>;
  }

  return (
    <WorkspaceProvider>
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 border-r border-slate-200 bg-white p-4">
        <p className="mb-6 px-3 text-lg font-bold text-indigo-700">DocuMind</p>
        <AppSidebar />
      </aside>
      <div className="flex-1">
        <header className="flex items-center justify-end gap-3 border-b border-slate-200 bg-white px-6 py-3">
          <span className="text-sm text-slate-600">{user.fullName}</span>
          <Button variant="ghost" onClick={() => logout().then(() => router.replace("/login"))}>
            Sign out
          </Button>
        </header>
        <main className="p-6">{children}</main>
      </div>
    </div>
    </WorkspaceProvider>
  );
}
