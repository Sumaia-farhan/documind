"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { createWorkspace, listWorkspaces, workspaceSchema, type WorkspaceInput } from "@/features/workspaces";
import { ApiError } from "@/lib/api-client";
import { useAuth } from "@/providers/auth-provider";

export default function WorkspacesPage() {
  const queryClient = useQueryClient();
  const { reload } = useAuth();
  const workspaces = useQuery({ queryKey: ["workspaces"], queryFn: listWorkspaces });
  const { register, handleSubmit, reset, formState } = useForm<WorkspaceInput>({ resolver: zodResolver(workspaceSchema) });

  const create = useMutation({
    mutationFn: createWorkspace,
    onSuccess: async () => {
      reset();
      await queryClient.invalidateQueries({ queryKey: ["workspaces"] });
      await reload();
    },
  });

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold">Workspaces</h1>

      <Card>
        <form onSubmit={handleSubmit((v) => create.mutate(v))} className="flex items-end gap-3" noValidate>
          <div className="flex-1">
            <Field label="New workspace name" {...register("name")} error={formState.errors.name?.message} />
          </div>
          <Button type="submit" disabled={create.isPending}>{create.isPending ? "Creating…" : "Create"}</Button>
        </form>
        {create.error && (
          <p role="alert" className="mt-2 text-sm text-red-600">
            {create.error instanceof ApiError ? create.error.message : "Could not create the workspace."}
          </p>
        )}
      </Card>

      <Card>
        {workspaces.isLoading && <p role="status" className="text-sm text-slate-500">Loading…</p>}
        {workspaces.isError && <p role="alert" className="text-sm text-red-600">Could not load workspaces.</p>}
        {workspaces.data?.length === 0 && <p className="text-sm text-slate-600">No workspaces yet. Create one above.</p>}
        <ul className="divide-y divide-slate-100">
          {workspaces.data?.map((w) => (
            <li key={w.id} className="flex items-center justify-between py-3 text-sm">
              <div>
                <p className="font-medium">{w.name}</p>
                <p className="text-slate-500">{w.memberCount} member{w.memberCount === 1 ? "" : "s"} · AI {w.aiEnabled ? "on" : "off"}</p>
              </div>
              <span className="rounded-full bg-slate-100 px-2 py-1 text-xs capitalize text-slate-700">{w.role}</span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
