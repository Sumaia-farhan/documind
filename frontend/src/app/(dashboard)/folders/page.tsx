"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { archiveFolder, createFolder, listFolders, updateFolder } from "@/features/folders";
import { useConfirmAction } from "@/hooks/use-confirm-action";
import { ApiError } from "@/lib/api-client";
import { folderPath } from "@/lib/format";
import { useWorkspace } from "@/providers/workspace-provider";
import type { Folder } from "@/types/api";

export default function FoldersPage() {
  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-2xl font-semibold">Folders</h1>
      <RequireWorkspace>{(ws) => <Folders ws={ws} />}</RequireWorkspace>
    </div>
  );
}

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong.";
}

function Folders({ ws }: { ws: string }) {
  const { workspace } = useWorkspace();
  const canEdit = workspace?.role !== "viewer";
  const queryClient = useQueryClient();
  const folders = useQuery({ queryKey: ["folders", ws], queryFn: () => listFolders(ws) });
  const [name, setName] = useState("");
  const [parentId, setParentId] = useState("");
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["folders", ws] });

  const create = useMutation({
    mutationFn: () => createFolder(ws, { name, parentId: parentId || null }),
    onSuccess: () => {
      setName("");
      refresh();
    },
  });
  const archive = useConfirmAction((id: string) => archiveFolder(ws, id), [["folders", ws]]);
  const all = folders.data ?? [];
  const sorted = [...all].sort((a, b) => folderPath(a.id, all).localeCompare(folderPath(b.id, all)));

  return (
    <>
      {canEdit && (
        <Card>
          <form className="grid items-end gap-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate(); }}>
            <Field label="New folder name" name="folder-name" value={name} onChange={(e) => setName(e.target.value)} />
            <Select label="Inside" value={parentId} onChange={(e) => setParentId(e.target.value)}>
              <option value="">Root</option>
              {sorted.map((f) => <option key={f.id} value={f.id}>{folderPath(f.id, all)}</option>)}
            </Select>
            <Button type="submit" disabled={create.isPending}>Create folder</Button>
          </form>
          {create.error && <p role="alert" className="mt-2 text-sm text-red-600">{errorText(create.error)}</p>}
        </Card>
      )}

      <Card>
        {folders.isLoading && <p role="status" className="text-sm text-slate-500">Loading…</p>}
        {all.length === 0 && !folders.isLoading && <p className="text-sm text-slate-600">No folders yet.</p>}
        {archive.error && <p role="alert" className="mb-2 text-sm text-red-600">{errorText(archive.error)}</p>}
        <ul className="divide-y divide-slate-100">
          {sorted.map((f) => (
            <FolderRow key={f.id} ws={ws} folder={f} all={all} canEdit={canEdit} onChanged={refresh}
              onArchive={() => archive.run(f.id, `Archive "${f.name}"? It must be empty.`)} />
          ))}
        </ul>
      </Card>
      <p className="text-sm text-slate-500">Folders organise documents; they never change who can see a document.</p>
    </>
  );
}

function FolderRow(props: { ws: string; folder: Folder; all: Folder[]; canEdit: boolean; onChanged: () => void; onArchive: () => void }) {
  const { ws, folder, all, canEdit, onChanged, onArchive } = props;
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(folder.name);
  const [parentId, setParentId] = useState(folder.parentId ?? "");
  const save = useMutation({
    mutationFn: () => updateFolder(ws, folder.id, { name, parentId: parentId || null }),
    onSuccess: () => {
      setEditing(false);
      onChanged();
    },
  });
  const depth = folderPath(folder.id, all).split(" / ").length - 1;

  if (editing) {
    return (
      <li className="py-3">
        <form className="grid items-end gap-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <Field label="Name" name={`name-${folder.id}`} value={name} onChange={(e) => setName(e.target.value)} />
          <Select label="Move to" value={parentId} onChange={(e) => setParentId(e.target.value)}>
            <option value="">Root</option>
            {all.filter((f) => f.id !== folder.id).map((f) => <option key={f.id} value={f.id}>{folderPath(f.id, all)}</option>)}
          </Select>
          <div className="flex gap-2">
            <Button type="submit" disabled={save.isPending}>Save</Button>
            <Button type="button" variant="ghost" onClick={() => setEditing(false)}>Cancel</Button>
          </div>
        </form>
        {save.error && <p role="alert" className="mt-2 text-sm text-red-600">{errorText(save.error)}</p>}
      </li>
    );
  }
  return (
    <li className="flex items-center justify-between py-2 text-sm" style={{ paddingLeft: `${depth * 1.25}rem` }}>
      <span>📁 {folder.name}</span>
      {canEdit && (
        <span className="flex gap-1">
          <Button variant="ghost" onClick={() => setEditing(true)}>Rename / move</Button>
          <Button variant="ghost" className="text-red-700" onClick={onArchive}>Archive</Button>
        </span>
      )}
    </li>
  );
}
