"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  archiveDocument,
  DocumentPreview,
  downloadRevision,
  getDocument,
  listRevisions,
  retryRevision,
  ShareControls,
  updateDocument,
} from "@/features/documents";
import { listFolders } from "@/features/folders";
import { ApiError } from "@/lib/api-client";
import { folderPath, formatBytes, formatDate } from "@/lib/format";
import { useWorkspace } from "@/providers/workspace-provider";
import type { DocumentDetail } from "@/types/api";

export default function DocumentPage() {
  const { id } = useParams<{ id: string }>();
  return <RequireWorkspace>{(ws) => <DocumentView ws={ws} id={id} />}</RequireWorkspace>;
}

function DocumentView({ ws, id }: { ws: string; id: string }) {
  const doc = useQuery({ queryKey: ["document", ws, id], queryFn: () => getDocument(ws, id) });
  const revisions = useQuery({ queryKey: ["revisions", ws, id], queryFn: () => listRevisions(ws, id) });
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const params = useSearchParams();
  const { workspace } = useWorkspace();
  const queryClient = useQueryClient();
  const retry = useMutation({
    mutationFn: (revId: string) => retryRevision(ws, id, revId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["document", ws, id] });
      queryClient.invalidateQueries({ queryKey: ["revisions", ws, id] });
    },
  });

  if (doc.isLoading) return <p role="status" className="text-sm text-slate-500">Loading…</p>;
  if (doc.isError || !doc.data) return <p role="alert" className="text-sm text-red-600">Document not found or not shared with you.</p>;
  const d = doc.data;
  const previewRev = params.get("rev") ?? d.activeRevisionId;
  const page = Number(params.get("page")) || undefined;

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-semibold">{d.title}</h1>
          <p className="text-sm text-slate-500">
            {d.fileType.toUpperCase()} · {d.visibility === "restricted" ? "Restricted" : "Whole workspace"} · updated {formatDate(d.updatedAt)}
          </p>
        </div>
        <StatusBadge status={d.status} />
      </div>

      {previewRev && <DocumentPreview ws={ws} doc={d} revisionId={previewRev} page={page} chunkId={params.get("chunk") ?? undefined} />}

      {d.canEdit && <EditCard ws={ws} doc={d} />}
      {d.canManagePermissions && <ShareControls ws={ws} doc={d} />}

      <Card>
        <h2 className="mb-3 font-medium">Version history</h2>
        {downloadError && <p role="alert" className="mb-2 text-sm text-red-600">{downloadError}</p>}
        {retry.error && <p role="alert" className="mb-2 text-sm text-red-600">{retry.error instanceof ApiError ? retry.error.message : "Could not reprocess."}</p>}
        <ul className="divide-y divide-slate-100">
          {revisions.data?.map((r) => (
            <li key={r.id} className="flex items-center justify-between py-2 text-sm">
              <div>
                <p className="font-medium">
                  v{r.revisionNo} · {r.originalName}
                  {r.id === d.activeRevisionId && <span className="ml-2 text-xs text-emerald-700">active</span>}
                  {r.id === d.pendingRevisionId && <span className="ml-2 text-xs text-amber-700">pending</span>}
                </p>
                <p className="text-slate-500">
                  {formatBytes(r.sizeBytes)} · {formatDate(r.createdAt)}
                  {r.status === "ready" && (r.embeddingModel ? " · keyword + semantic" : " · keyword only")}
                  {r.errorCode && <span className="text-red-600"> · {r.errorCode.replaceAll("_", " ").toLowerCase()}</span>}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={r.status} />
                {d.canEdit && (r.status === "failed" || (r.status === "ready" && !r.embeddingModel && workspace?.aiEnabled)) && (
                  <Button variant="ghost" disabled={retry.isPending} onClick={() => retry.mutate(r.id)}>
                    {r.status === "failed" ? "Retry" : "Add semantic index"}
                  </Button>
                )}
                <Button variant="ghost" onClick={() => downloadRevision(ws, d.id, r).catch(() => setDownloadError("Download failed."))}>
                  Download
                </Button>
              </div>
            </li>
          ))}
        </ul>
      </Card>
      {workspace?.aiEnabled && d.activeRevisionId && (
        <Card className="flex items-center justify-between">
          <p className="text-sm text-slate-700">Summarize this document, pull out dates, contacts or action items, or compare versions.</p>
          <Link href={`/ai-tools?documentId=${d.id}`} className="text-sm font-medium text-indigo-700 hover:underline">Open AI tools →</Link>
        </Card>
      )}
    </div>
  );
}

function EditCard({ ws, doc }: { ws: string; doc: DocumentDetail }) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const folders = useQuery({ queryKey: ["folders", ws], queryFn: () => listFolders(ws) });
  const [title, setTitle] = useState(doc.title);
  const [tags, setTags] = useState(doc.tags.join(", "));
  const [folderId, setFolderId] = useState(doc.folderId ?? "");

  const save = useMutation({
    mutationFn: () =>
      updateDocument(ws, doc.id, {
        title,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
        folderId: folderId || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["document", ws, doc.id] });
      queryClient.invalidateQueries({ queryKey: ["documents", ws] });
    },
  });
  const archive = useMutation({
    mutationFn: () => archiveDocument(ws, doc.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents", ws] });
      router.push("/documents");
    },
  });

  return (
    <Card>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <Field label="Title" name="title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <Field label="Tags (comma separated)" name="tags" value={tags} onChange={(e) => setTags(e.target.value)} />
        <Select label="Folder" value={folderId} onChange={(e) => setFolderId(e.target.value)}>
          <option value="">Root</option>
          {(folders.data ?? []).map((f, _i, all) => <option key={f.id} value={f.id}>{folderPath(f.id, all)}</option>)}
        </Select>
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save"}</Button>
          <Button type="button" variant="ghost" className="text-red-700"
            onClick={() => window.confirm("Archive this document? It disappears from the library for everyone.") && archive.mutate()}>
            Archive
          </Button>
          {save.isSuccess && <p role="status" className="text-sm text-emerald-700">Saved.</p>}
          {(save.error ?? archive.error) && (
            <p role="alert" className="text-sm text-red-600">
              {(save.error ?? archive.error) instanceof ApiError ? (save.error ?? archive.error)!.message : "Something went wrong."}
            </p>
          )}
        </div>
      </form>
    </Card>
  );
}
