"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { getUsage } from "@/features/ai-tools";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { changeRole, inviteMember, listMembers, removeMember } from "@/features/members";
import { updateWorkspace } from "@/features/workspaces";
import { useConfirmAction } from "@/hooks/use-confirm-action";
import { ApiError } from "@/lib/api-client";
import { useAuth } from "@/providers/auth-provider";
import { useWorkspace } from "@/providers/workspace-provider";

export default function SettingsPage() {
  const { workspace } = useWorkspace();
  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-2xl font-semibold">Workspace settings</h1>
      <RequireWorkspace>
        {(ws) => (workspace?.role === "owner" ? <><AiSettings /><UsageCard ws={ws} /><Members ws={ws} /></> : <p className="text-sm text-slate-600">Only the workspace owner manages settings and members.</p>)}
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

function AiSettings() {
  const { workspace } = useWorkspace();
  const { reload } = useAuth();
  // Local state so the checkbox follows the click at once; it rolls back if saving fails.
  const [enabled, setEnabled] = useState(Boolean(workspace?.aiEnabled));
  const toggle = useMutation({
    mutationFn: (aiEnabled: boolean) => updateWorkspace(workspace!.id, { aiEnabled }),
    onSuccess: () => reload(),
    onError: (_e, aiEnabled) => setEnabled(!aiEnabled),
  });
  if (!workspace) return null;
  return (
    <Card className="space-y-3">
      <h2 className="font-medium">AI features</h2>
      <p className="text-sm text-slate-600">
        When on, document passages and questions are sent to OpenRouter to create search vectors and answers.
        OpenRouter is asked not to keep or train on them. When off, search still works with keywords and nothing leaves this server.
      </p>
      <label className="flex items-center gap-2 text-sm font-medium">
        <input type="checkbox" checked={enabled}
          onChange={(e) => { setEnabled(e.target.checked); toggle.mutate(e.target.checked); }} className="h-4 w-4" />
        Allow AI processing for this workspace
      </label>
      {enabled && (
        <p className="text-xs text-slate-500">Documents indexed while AI was off stay keyword-only until you choose “Add semantic index” on them.</p>
      )}
      {toggle.error && <p role="alert" className="text-sm text-red-600">{toggle.error instanceof ApiError ? toggle.error.message : "Could not update."}</p>}
    </Card>
  );
}

function UsageCard({ ws }: { ws: string }) {
  const usage = useQuery({ queryKey: ["usage", ws], queryFn: () => getUsage(ws) });
  if (!usage.data) return null;
  const u = usage.data;
  const totals = u.runs.reduce(
    (t, r) => ({ runs: t.runs + r.runs, tokens: t.tokens + r.tokensIn + r.tokensOut, cost: t.cost + r.cost, failed: t.failed + r.failed }),
    { runs: 0, tokens: 0, cost: 0, failed: 0 },
  );
  return (
    <Card className="space-y-3">
      <h2 className="font-medium">AI usage (last 14 days)</h2>
      <p className="text-sm text-slate-700">Today: {u.today} of {u.dailyLimit} requests.</p>
      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <div><dt className="text-slate-500">Runs</dt><dd className="font-medium">{totals.runs}</dd></div>
        <div><dt className="text-slate-500">Tokens</dt><dd className="font-medium">{totals.tokens.toLocaleString()}</dd></div>
        <div><dt className="text-slate-500">Reported cost</dt><dd className="font-medium">${totals.cost.toFixed(4)}</dd></div>
        <div><dt className="text-slate-500">Failed</dt><dd className="font-medium">{totals.failed}</dd></div>
      </dl>
      {u.runs.length > 0 && (
        <table className="w-full text-left text-sm">
          <thead><tr className="text-slate-500"><th className="py-1">Day</th><th>Feature</th><th>Runs</th><th>Tokens</th></tr></thead>
          <tbody>
            {u.runs.map((r) => (
              <tr key={`${r.day}-${r.agent}`}><td className="py-1">{r.day}</td><td className="capitalize">{r.agent}</td><td>{r.runs}</td><td>{(r.tokensIn + r.tokensOut).toLocaleString()}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}
