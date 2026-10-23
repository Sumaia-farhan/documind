"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { listCollections } from "@/features/collections";
import { listDocuments, uploadDocument } from "@/features/documents";
import { listFolders } from "@/features/folders";
import { ApiError } from "@/lib/api-client";
import { folderPath, formatDate } from "@/lib/format";
import { useWorkspace } from "@/providers/workspace-provider";

export default function LibraryPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Library</h1>
      <RequireWorkspace>{(ws) => <Library ws={ws} />}</RequireWorkspace>
    </div>
  );
}

function Library({ ws }: { ws: string }) {
  const { workspace } = useWorkspace();
  const canUpload = workspace?.role !== "viewer";
  const [filters, setFilters] = useState({ q: "", folderId: "", collectionId: "", type: "", page: 1 });
  const [view, setView] = useState<"list" | "grid">("list");

  const docs = useQuery({ queryKey: ["documents", ws, filters], queryFn: () => listDocuments(ws, filters) });
  const folders = useQuery({ queryKey: ["folders", ws], queryFn: () => listFolders(ws) });
  const collections = useQuery({ queryKey: ["collections", ws], queryFn: () => listCollections(ws) });
  const allFolders = folders.data ?? [];
  const set = (patch: Partial<typeof filters>) => setFilters((f) => ({ ...f, ...patch, page: patch.page ?? 1 }));
  const total = docs.data?.meta?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / 25));

  return (
    <>
      {canUpload && <UploadCard ws={ws} folders={allFolders} />}

      <Card className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-4">
          <div className="space-y-1">
            <label htmlFor="q" className="block text-sm font-medium text-slate-700">Search titles</label>
            <input id="q" value={filters.q} onChange={(e) => set({ q: e.target.value })}
              className="block w-full rounded-md border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <Select label="Folder" value={filters.folderId} onChange={(e) => set({ folderId: e.target.value })}>
            <option value="">All folders</option>
            {allFolders.map((f) => <option key={f.id} value={f.id}>{folderPath(f.id, allFolders)}</option>)}
          </Select>
          <Select label="Collection" value={filters.collectionId} onChange={(e) => set({ collectionId: e.target.value })}>
            <option value="">All collections</option>
            {collections.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
          <Select label="Type" value={filters.type} onChange={(e) => set({ type: e.target.value })}>
            <option value="">All types</option>
            <option value="pdf">PDF</option>
            <option value="docx">DOCX</option>
            <option value="txt">TXT</option>
          </Select>
        </div>

        <div className="flex items-center justify-between">
          <p className="text-sm text-slate-600" role="status">{total} document{total === 1 ? "" : "s"}</p>
          <div className="flex gap-1" role="group" aria-label="Layout">
            <Button variant="ghost" aria-pressed={view === "list"} onClick={() => setView("list")}>List</Button>
            <Button variant="ghost" aria-pressed={view === "grid"} onClick={() => setView("grid")}>Grid</Button>
          </div>
        </div>

        {docs.isLoading && <p role="status" className="text-sm text-slate-500">Loading…</p>}
        {docs.isError && <p role="alert" className="text-sm text-red-600">Could not load documents.</p>}
        {docs.data?.data.length === 0 && (
          <p className="py-8 text-center text-sm text-slate-600">
            {canUpload ? "No documents yet. Upload a PDF, DOCX or TXT file above." : "No documents are shared with you yet."}
          </p>
        )}

        <ul className={view === "grid" ? "grid gap-3 sm:grid-cols-3" : "divide-y divide-slate-100"}>
          {docs.data?.data.map((d) => (
            <li key={d.id} className={view === "grid" ? "rounded-md border border-slate-200 p-3" : "py-3"}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <Link href={`/documents/${d.id}`} className="font-medium text-indigo-700 hover:underline">{d.title}</Link>
                  <p className="text-xs text-slate-500">
                    {d.fileType.toUpperCase()} · {d.folderId ? folderPath(d.folderId, allFolders) || "—" : "Root"} · {formatDate(d.updatedAt)}
                    {d.visibility === "restricted" && " · Restricted"}
                  </p>
                  {d.tags.length > 0 && <p className="mt-1 text-xs text-slate-600">{d.tags.join(", ")}</p>}
                </div>
                <StatusBadge status={d.status} />
              </div>
            </li>
          ))}
        </ul>

        {pages > 1 && (
          <div className="flex items-center justify-end gap-2 text-sm">
            <Button variant="ghost" disabled={filters.page <= 1} onClick={() => set({ page: filters.page - 1 })}>Previous</Button>
            <span>Page {filters.page} of {pages}</span>
            <Button variant="ghost" disabled={filters.page >= pages} onClick={() => set({ page: filters.page + 1 })}>Next</Button>
          </div>
        )}
      </Card>
    </>
  );
}

function UploadCard({ ws, folders }: { ws: string; folders: { id: string; name: string; parentId: string | null }[] }) {
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [folderId, setFolderId] = useState("");
  const [visibility, setVisibility] = useState<"workspace" | "restricted">("workspace");
  const [progress, setProgress] = useState(0);

  const upload = useMutation({
    mutationFn: () => uploadDocument(ws, { file: file!, folderId: folderId || undefined, visibility }, setProgress),
    onSuccess: () => {
      setFile(null);
      setProgress(0);
      queryClient.invalidateQueries({ queryKey: ["documents", ws] });
    },
  });

  return (
    <Card>
      <h2 className="mb-3 font-medium">Upload a document</h2>
      <form
        className="grid items-end gap-3 sm:grid-cols-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (file) upload.mutate();
        }}
      >
        <div className="space-y-1 sm:col-span-2">
          <label htmlFor="file" className="block text-sm font-medium text-slate-700">File (PDF, DOCX or TXT, up to 20 MB)</label>
          <input id="file" type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="block w-full text-sm" />
        </div>
        <Select label="Folder" value={folderId} onChange={(e) => setFolderId(e.target.value)}>
          <option value="">Root</option>
          {folders.map((f) => <option key={f.id} value={f.id}>{folderPath(f.id, folders)}</option>)}
        </Select>
        <Select label="Visibility" value={visibility} onChange={(e) => setVisibility(e.target.value as "workspace" | "restricted")}>
          <option value="workspace">Whole workspace</option>
          <option value="restricted">Restricted</option>
        </Select>
        <div className="sm:col-span-4 flex items-center gap-3">
          <Button type="submit" disabled={!file || upload.isPending}>{upload.isPending ? "Uploading…" : "Upload"}</Button>
          {upload.isPending && (
            <progress value={progress} max={100} aria-label="Upload progress" className="h-2 w-48" />
          )}
          {upload.isSuccess && <p role="status" className="text-sm text-emerald-700">Uploaded. Processing has started; the status changes to ready when it is searchable.</p>}
          {upload.error && (
            <p role="alert" className="text-sm text-red-600">
              {upload.error instanceof ApiError ? upload.error.message : "Upload failed."}
            </p>
          )}
        </div>
      </form>
    </Card>
  );
}
