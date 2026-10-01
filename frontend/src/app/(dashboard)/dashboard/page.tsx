"use client";

import Link from "next/link";
import { Card } from "@/components/ui/card";
import { useAuth } from "@/providers/auth-provider";

export default function DashboardPage() {
  const { user } = useAuth();
  const workspaces = user?.workspaces ?? [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Welcome, {user?.fullName}</h1>
      <Card>
        <h2 className="mb-2 font-medium">Your workspaces</h2>
        {workspaces.length === 0 ? (
          <p className="text-sm text-slate-600">
            You are not in a workspace yet.{" "}
            <Link href="/workspaces" className="text-indigo-600 hover:underline">Create your first workspace</Link>.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {workspaces.map((w) => (
              <li key={w.id} className="flex justify-between py-2 text-sm">
                <span>{w.name}</span>
                <span className="capitalize text-slate-500">{w.role}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <p className="text-sm text-slate-500">Document counts, uploads and indexing status arrive in Phase 2.</p>
    </div>
  );
}
