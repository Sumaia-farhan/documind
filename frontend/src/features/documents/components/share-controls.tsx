"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { listMembers } from "@/features/members";
import { ApiError } from "@/lib/api-client";
import type { DocumentDetail } from "@/types/api";
import { getPermissions, setPermissions } from "../services/document-service";

type Grant = { userId: string; permission: "read" | "edit" };

export function ShareControls({ ws, doc }: { ws: string; doc: DocumentDetail }) {
  const queryClient = useQueryClient();
  const perms = useQuery({ queryKey: ["permissions", ws, doc.id], queryFn: () => getPermissions(ws, doc.id) });
  // Only the owner can list members; editors can still switch visibility and keep existing grants.
  const members = useQuery({ queryKey: ["members", ws], queryFn: () => listMembers(ws), retry: false });
  const [visibility, setVisibility] = useState<"workspace" | "restricted">(doc.visibility);
  const [grants, setGrants] = useState<Grant[]>([]);

  useEffect(() => {
    if (perms.data) {
      setVisibility(perms.data.visibility);
      setGrants(perms.data.grants.map(({ userId, permission }) => ({ userId, permission })));
    }
  }, [perms.data]);

  const save = useMutation({
    mutationFn: () => setPermissions(ws, doc.id, { visibility, grants: visibility === "restricted" ? grants : [] }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["permissions", ws, doc.id] });
      queryClient.invalidateQueries({ queryKey: ["document", ws, doc.id] });
    },
  });

  const others = (members.data ?? []).filter((m) => m.role !== "owner" && m.userId !== doc.createdBy);
  const nameOf = (id: string) =>
    members.data?.find((m) => m.userId === id)?.fullName ?? perms.data?.grants.find((g) => g.userId === id)?.fullName ?? "Member";
  const toggle = (userId: string, permission: Grant["permission"] | "none") =>
    setGrants((g) => [...g.filter((x) => x.userId !== userId), ...(permission === "none" ? [] : [{ userId, permission }])]);

  return (
    <Card className="space-y-4">
      <h2 className="font-medium">Sharing</h2>
      <Select label="Who can see this document" name="visibility" value={visibility} onChange={(e) => setVisibility(e.target.value as typeof visibility)}>
        <option value="workspace">Everyone in the workspace</option>
        <option value="restricted">Only people I choose</option>
      </Select>
      {visibility === "restricted" && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-slate-700">People with access (the owner always has access)</legend>
          {(others.length ? others.map((m) => ({ userId: m.userId, role: m.role })) : grants.map((g) => ({ userId: g.userId, role: "editor" as const })))
            .map(({ userId, role }) => (
              <div key={userId} className="flex items-center justify-between text-sm">
                <span>{nameOf(userId)}</span>
                <select aria-label={`Access for ${nameOf(userId)}`} className="rounded-md border border-slate-300 px-2 py-1"
                  value={grants.find((g) => g.userId === userId)?.permission ?? "none"}
                  onChange={(e) => toggle(userId, e.target.value as Grant["permission"] | "none")}>
                  <option value="none">No access</option>
                  <option value="read">Can view</option>
                  {role === "editor" && <option value="edit">Can edit</option>}
                </select>
              </div>
            ))}
          {!others.length && !grants.length && <p className="text-sm text-slate-500">No one else has access.</p>}
        </fieldset>
      )}
      <div className="flex items-center gap-3">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>{save.isPending ? "Saving…" : "Save sharing"}</Button>
        {save.isSuccess && <p role="status" className="text-sm text-emerald-700">Sharing updated.</p>}
        {save.error && <p role="alert" className="text-sm text-red-600">{save.error instanceof ApiError ? save.error.message : "Could not save."}</p>}
      </div>
    </Card>
  );
}
