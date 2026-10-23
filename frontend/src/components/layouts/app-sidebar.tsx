"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useWorkspace } from "@/providers/workspace-provider";

const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/documents", label: "Library" },
  { href: "/search", label: "Search" },
  { href: "/assistant", label: "Assistant" },
  { href: "/ai-tools", label: "AI tools" },
  { href: "/folders", label: "Folders" },
  { href: "/collections", label: "Collections" },
  { href: "/workspaces", label: "Workspaces" },
  { href: "/settings", label: "Settings", ownerOnly: true },
];

export function AppSidebar() {
  const pathname = usePathname();
  const { workspace, workspaces, select } = useWorkspace();

  return (
    <div className="space-y-6">
      {workspaces.length > 0 && (
        <div>
          <label htmlFor="workspace-switcher" className="mb-1 block px-3 text-xs font-medium uppercase text-slate-500">
            Workspace
          </label>
          <select
            id="workspace-switcher"
            value={workspace?.id ?? ""}
            onChange={(e) => select(e.target.value)}
            className="w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm"
          >
            {workspaces.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </div>
      )}
      <nav aria-label="Main" className="flex flex-col gap-1">
        {NAV.filter((item) => !item.ownerOnly || workspace?.role === "owner").map((item) => {
          const active = pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`rounded-md px-3 py-2 text-sm font-medium ${active ? "bg-indigo-50 text-indigo-700" : "text-slate-700 hover:bg-slate-100"}`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
