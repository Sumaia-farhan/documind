"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { archiveCollection, createCollection, listCollections, updateCollection } from "@/features/collections";
import { listDocuments } from "@/features/documents";
import { useConfirmAction } from "@/hooks/use-confirm-action";
import { ApiError } from "@/lib/api-client";
import { useWorkspace } from "@/providers/workspace-provider";
import type { Collection, DocumentItem } from "@/types/api";

export default function CollectionsPage() {
  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-2xl font-semibold">Collections</h1>
      <RequireWorkspace>{(ws) => <Collections ws={ws} />}</RequireWorkspace>
    </div>
  );
}

function Collections({ ws }: { ws: string }) {
  const { workspace } = useWorkspace();
  const canEdit = workspace?.role !== "viewer";
  const queryClient = useQueryClient();
  const collections = useQuery({ queryKey: ["collections", ws], queryFn: () => listCollections(ws) });
  const docs = useQuery({ queryKey: ["documents", ws, "all"], queryFn: () => listDocuments(ws, { page: 1 }) });
  const [name, setName] = useState("");

  const create = useMutation({
    mutationFn: () => createCollection(ws, name),
    onSuccess: () => {
      setName("");
      queryClient.invalidateQueries({ queryKey: ["collections", ws] });
    },
  });
  const archive = useConfirmAction((id: string) => archiveCollection(ws, id), [["collections", ws]]);

  return (
    <>
      {canEdit && (
        <Card>
          <form className="flex items-end gap-3" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate(); }}>
            <div className="flex-1">
              <Field label="New collection name" name="collection-name" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <Button type="submit" disabled={create.isPending}>Create</Button>
          </form>
          {create.error && (
            <p role="alert" className="mt-2 text-sm text-red-600">
              {create.error instanceof ApiError ? create.error.message : "Could not create the collection."}
            </p>
          )}
        </Card>
      )}
      {collections.isLoading && <p role="status" className="text-sm text-slate-500">Loading…</p>}
      {collections.data?.length === 0 && <p className="text-sm text-slate-600">No collections yet. Group documents from any folder here.</p>}
      {collections.data?.map((c) => (
        <CollectionCard key={c.id} ws={ws} collection={c} documents={docs.data?.data ?? []} canEdit={canEdit}
          onArchive={() => archive.run(c.id, `Archive "${c.name}"? Its documents are not deleted.`)} />
      ))}
    </>
  );
}

function CollectionCard(props: { ws: string; collection: Collection; documents: DocumentItem[]; canEdit: boolean; onArchive: () => void }) {
  const { ws, collection, documents, canEdit, onArchive } = props;
  const queryClient = useQueryClient();
  const [toAdd, setToAdd] = useState("");
  const change = useMutation({
    mutationFn: (body: { addDocumentIds?: string[]; removeDocumentIds?: string[] }) => updateCollection(ws, collection.id, body),
    onSuccess: () => {
      setToAdd("");
      queryClient.invalidateQueries({ queryKey: ["collections", ws] });
    },
  });
  const byId = new Map(documents.map((d) => [d.id, d]));
  const addable = documents.filter((d) => !collection.documentIds.includes(d.id));

  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="font-medium">{collection.name} <span className="text-sm text-slate-500">({collection.documentCount})</span></h2>
        {canEdit && <Button variant="ghost" className="text-red-700" onClick={onArchive}>Archive</Button>}
      </div>
      <ul className="divide-y divide-slate-100 text-sm">
        {collection.documentIds.map((id) => (
          <li key={id} className="flex items-center justify-between py-1.5">
            <Link href={`/documents/${id}`} className="text-indigo-700 hover:underline">{byId.get(id)?.title ?? "Document"}</Link>
            {canEdit && <Button variant="ghost" onClick={() => change.mutate({ removeDocumentIds: [id] })}>Remove</Button>}
          </li>
        ))}
      </ul>
      {canEdit && addable.length > 0 && (
        <form className="flex items-end gap-3" onSubmit={(e) => { e.preventDefault(); if (toAdd) change.mutate({ addDocumentIds: [toAdd] }); }}>
          <div className="flex-1">
            <Select label="Add a document" value={toAdd} onChange={(e) => setToAdd(e.target.value)}>
              <option value="">Choose…</option>
              {addable.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
            </Select>
          </div>
          <Button type="submit" disabled={!toAdd || change.isPending}>Add</Button>
        </form>
      )}
      {change.error && <p role="alert" className="text-sm text-red-600">{change.error instanceof ApiError ? change.error.message : "Update failed."}</p>}
    </Card>
  );
}
