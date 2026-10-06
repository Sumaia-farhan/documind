"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { getDashboard } from "@/features/dashboard";
import { formatDate } from "@/lib/format";
import { useAuth } from "@/providers/auth-provider";
import { useWorkspace } from "@/providers/workspace-provider";

export default function DashboardPage() {
  const { user } = useAuth();
  const { workspace } = useWorkspace();
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">
        Welcome, {user?.fullName}
        {workspace && <span className="ml-2 text-base font-normal text-slate-500">· {workspace.name}</span>}
      </h1>
      <RequireWorkspace>{(ws) => <Overview ws={ws} />}</RequireWorkspace>
    </div>
  );
}

function Overview({ ws }: { ws: string }) {
  const dash = useQuery({ queryKey: ["dashboard", ws], queryFn: () => getDashboard(ws) });
  if (dash.isLoading) return <p role="status" className="text-sm text-slate-500">Loading…</p>;
  if (dash.isError || !dash.data) return <p role="alert" className="text-sm text-red-600">Could not load the dashboard.</p>;
  const d = dash.data;
  const tiles = [
    { label: "Documents", value: d.documentCount },
    { label: "Ready", value: d.statusCounts.ready ?? 0 },
    { label: "Waiting to index", value: (d.statusCounts.uploaded ?? 0) + (d.statusCounts.parsing ?? 0) + (d.statusCounts.indexing ?? 0) },
    { label: "Failed", value: d.statusCounts.failed ?? 0 },
  ];

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-4">
        {tiles.map((t) => (
          <div key={t.label} className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-sm text-slate-500">{t.label}</p>
            <p className="text-2xl font-semibold">{t.value}</p>
          </div>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-medium">Recent uploads</h2>
            <Link href="/documents" className="text-sm text-indigo-600 hover:underline">Upload or browse</Link>
          </div>
          {d.recentDocuments.length === 0 ? (
            <p className="text-sm text-slate-600">Nothing uploaded yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {d.recentDocuments.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between py-2">
                  <Link href={`/documents/${doc.id}`} className="text-indigo-700 hover:underline">{doc.title}</Link>
                  <StatusBadge status={doc.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <h2 className="mb-2 font-medium">Recent activity</h2>
          {d.recentActivity.length === 0 ? (
            <p className="text-sm text-slate-600">No activity yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {d.recentActivity.map((a) => (
                <li key={a.id} className="flex justify-between py-2">
                  <span>{a.action.replace(".", " ").replace("_", " ")}</span>
                  <span className="text-slate-500">{formatDate(a.createdAt)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
