"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { listCollections } from "@/features/collections";
import { listFolders } from "@/features/folders";
import { search } from "@/features/search";
import { ApiError } from "@/lib/api-client";
import { folderPath } from "@/lib/format";
import { describeLocator, sourceHref } from "@/lib/locator";
import type { SearchMode } from "@/types/api";

export default function SearchPage() {
  return (
    <div className="max-w-4xl space-y-6">
      <h1 className="text-2xl font-semibold">Search</h1>
      <RequireWorkspace>{(ws) => <Search ws={ws} />}</RequireWorkspace>
    </div>
  );
}

function Search({ ws }: { ws: string }) {
  const [draft, setDraft] = useState({ q: "", mode: "hybrid" as SearchMode, folderId: "", collectionId: "" });
  const [submitted, setSubmitted] = useState<typeof draft | null>(null);
  const folders = useQuery({ queryKey: ["folders", ws], queryFn: () => listFolders(ws) });
  const collections = useQuery({ queryKey: ["collections", ws], queryFn: () => listCollections(ws) });
  const results = useQuery({
    queryKey: ["search", ws, submitted],
    queryFn: () => search(ws, submitted!),
    enabled: Boolean(submitted?.q.trim()),
  });
  const allFolders = folders.data ?? [];

  return (
    <>
      <Card>
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); setSubmitted({ ...draft }); }}>
          <div className="flex gap-3">
            <label htmlFor="search-q" className="sr-only">Search your documents</label>
            <input id="search-q" value={draft.q} maxLength={1000} onChange={(e) => setDraft({ ...draft, q: e.target.value })}
              placeholder="e.g. refund period for annual plans"
              className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm" />
            <Button type="submit" disabled={!draft.q.trim()}>Search</Button>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Select label="Mode" name="mode" value={draft.mode} onChange={(e) => setDraft({ ...draft, mode: e.target.value as SearchMode })}>
              <option value="hybrid">Hybrid (keywords + meaning)</option>
              <option value="keyword">Keyword</option>
              <option value="semantic">Semantic (meaning)</option>
            </Select>
            <Select label="Folder" name="folderId" value={draft.folderId} onChange={(e) => setDraft({ ...draft, folderId: e.target.value })}>
              <option value="">All folders</option>
              {allFolders.map((f) => <option key={f.id} value={f.id}>{folderPath(f.id, allFolders)}</option>)}
            </Select>
            <Select label="Collection" name="collectionId" value={draft.collectionId} onChange={(e) => setDraft({ ...draft, collectionId: e.target.value })}>
              <option value="">All collections</option>
              {collections.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          </div>
        </form>
      </Card>

      {results.isFetching && <p role="status" className="text-sm text-slate-500">Searching…</p>}
      {results.error && <p role="alert" className="text-sm text-red-600">{results.error instanceof ApiError ? results.error.message : "Search failed."}</p>}
      {results.data && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-slate-600">
            {results.data.results.length} result{results.data.results.length === 1 ? "" : "s"} · {results.data.mode} search
          </p>
          {results.data.notice && <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-800">{results.data.notice}</p>}
          {results.data.results.length === 0 && (
            <p className="text-sm text-slate-600">No matching passages in documents you can access. Documents appear here once indexing is finished.</p>
          )}
          {results.data.results.map((r) => (
            <Card key={r.chunkId} className="space-y-1">
              <Link href={sourceHref(r)} className="font-medium text-indigo-700 hover:underline">{r.title}</Link>
              <p className="text-xs text-slate-500">{describeLocator(r.locator)}{r.heading ? ` · ${r.heading}` : ""}</p>
              <p className="whitespace-pre-line text-sm text-slate-700">{r.excerpt}</p>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
