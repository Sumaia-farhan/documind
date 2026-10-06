"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { changeRole, inviteMember, listMembers, removeMember } from "@/features/members";
import { useConfirmAction } from "@/hooks/use-confirm-action";
import { ApiError } from "@/lib/api-client";
import { useWorkspace } from "@/providers/workspace-provider";

export default function SettingsPage() {
  const { workspace } = useWorkspace();
  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-2xl font-semibold">Members</h1>
      <RequireWorkspace>
        {(ws) => (workspace?.role === "owner" ? <Members ws={ws} /> : <p className="text-sm text-slate-600">Only the workspace owner manages members.</p>)}
      </RequireWorkspace>
    </div>
  );
}

function Members({ ws }: { ws: string }) {
  const members = useQuery({ queryKey: ["members", ws], queryFn: () => listMembers(ws) });
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"editor" | "viewer">("viewer");
  const [link, setLink] = useState<string | null>(null);

  const invite = useMutation({
    mutationFn: () => inviteMember(ws, { email, role }),
    onSuccess: (inv) => {
      setEmail("");
      setLink(`${window.location.origin}/invite/${inv.token}`);
    },
  });
  const setMemberRole = useConfirmAction(
    ({ userId, role }: { userId: string; role: "editor" | "viewer" }) => changeRole(ws, userId, role),
    [["members", ws]],
  );
  const remove = useConfirmAction((userId: string) => removeMember(ws, userId), [["members", ws]]);
  const error = invite.error ?? setMemberRole.error ?? remove.error;

  return (
    <>
      <Card>
        <h2 className="mb-3 font-medium">Invite someone</h2>
        <form className="grid items-end gap-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); if (email) invite.mutate(); }}>
          <Field label="Email" name="invite-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Select label="Role" value={role} onChange={(e) => setRole(e.target.value as "editor" | "viewer")}>
            <option value="viewer">Viewer</option>
            <option value="editor">Editor</option>
          </Select>
          <Button type="submit" disabled={invite.isPending}>Create invite link</Button>
        </form>
        {link && (
          <div className="mt-3 rounded-md bg-slate-50 p-3 text-sm">
            <p className="mb-1 text-slate-700">Send this one-time link to them (it expires in 7 days and is shown only once):</p>
            <code className="break-all">{link}</code>
          </div>
        )}
      </Card>

      <Card>
        {error && <p role="alert" className="mb-2 text-sm text-red-600">{error instanceof ApiError ? error.message : "Something went wrong."}</p>}
        <ul className="divide-y divide-slate-100">
          {members.data?.map((m) => (
            <li key={m.userId} className="flex items-center justify-between py-3 text-sm">
              <div>
                <p className="font-medium">{m.fullName}</p>
                <p className="text-slate-500">{m.email}</p>
              </div>
              {m.role === "owner" ? (
                <span className="text-xs font-medium uppercase text-slate-500">Owner</span>
              ) : (
                <div className="flex items-center gap-2">
                  <label className="sr-only" htmlFor={`role-${m.userId}`}>Role for {m.fullName}</label>
                  <select id={`role-${m.userId}`} value={m.role}
                    onChange={(e) => setMemberRole.run({ userId: m.userId, role: e.target.value as "editor" | "viewer" }, `Change ${m.fullName}'s role to ${e.target.value}?`)}
                    className="rounded-md border border-slate-300 px-2 py-1 text-sm">
                    <option value="viewer">Viewer</option>
                    <option value="editor">Editor</option>
                  </select>
                  <Button variant="ghost" className="text-red-700" onClick={() => remove.run(m.userId, `Remove ${m.fullName} from this workspace?`)}>
                    Remove
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </>
  );
}
