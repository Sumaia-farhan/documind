"use client";

import { useMutation } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { acceptInvitation } from "@/features/members";
import { ApiError } from "@/lib/api-client";
import { useAuth } from "@/providers/auth-provider";
import { useWorkspace } from "@/providers/workspace-provider";

export default function InvitePage() {
  const { token } = useParams<{ token: string }>();
  const { user, reload } = useAuth();
  const { select } = useWorkspace();
  const router = useRouter();
  const accept = useMutation({
    mutationFn: () => acceptInvitation(token),
    onSuccess: async (ws) => {
      await reload();
      select(ws.id);
      router.push("/dashboard");
    },
  });

  return (
    <Card className="max-w-md">
      <h1 className="mb-2 text-lg font-semibold">Join a workspace</h1>
      <p className="mb-4 text-sm text-slate-600">You are signed in as {user?.email}. The invitation must be for this email.</p>
      <Button onClick={() => accept.mutate()} disabled={accept.isPending}>{accept.isPending ? "Joining…" : "Accept invitation"}</Button>
      {accept.error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {accept.error instanceof ApiError ? accept.error.message : "Could not accept the invitation."}
        </p>
      )}
    </Card>
  );
}
