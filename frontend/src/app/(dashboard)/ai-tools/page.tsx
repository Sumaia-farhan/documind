"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { compare, extract, listArtifacts, listReadyDocuments, summarize } from "@/features/ai-tools";
import { listRevisions } from "@/features/documents";
import { ApiError } from "@/lib/api-client";
import { formatDate } from "@/lib/format";
import { useWorkspace } from "@/providers/workspace-provider";
import type { DocumentItem, ExtractionPreset } from "@/types/api";

const TYPE_LABEL = { summary: "Summary", comparison: "Comparison", extraction: "Extraction" } as const;

export default function AiToolsPage() {
  const { workspace } = useWorkspace();
  return (
    <div className="max-w-4xl space-y-6">
      <h1 className="text-2xl font-semibold">AI tools</h1>
      <RequireWorkspace>
        {(ws) =>
          workspace?.aiEnabled ? (
            <Suspense>
              <Tools ws={ws} />
            </Suspense>
          ) : (
            <Card>
              <p className="text-sm text-slate-700">
                AI features are off for this workspace.{" "}
                {workspace?.role === "owner" ? <Link href="/settings" className="text-indigo-600 hover:underline">Turn them on in settings.</Link> : "Ask the owner to turn them on."}
              </p>
            </Card>
          )
        }
      </RequireWorkspace>
    </div>
  );
}

function Tools({ ws }: { ws: string }) {
  const preselected = useSearchParams().get("documentId") ?? "";
  const docs = useQuery({ queryKey: ["ready-documents", ws], queryFn: () => listReadyDocuments(ws) });
  const all = docs.data ?? [];
  return (
    <>
      {docs.isSuccess && all.length === 0 && (
        <Card><p className="text-sm text-slate-600">Upload a document and wait for it to finish processing first.</p></Card>
      )}
      {all.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-3">
          <SummarizeCard ws={ws} docs={all} initial={preselected} />
          <ExtractCard ws={ws} docs={all} initial={preselected} />
          <CompareCard ws={ws} docs={all} initial={preselected} />
        </div>
      )}
      <ArtifactList ws={ws} />
    </>
  );
}

function DocSelect({ label, name, docs, value, onChange }: { label: string; name: string; docs: DocumentItem[]; value: string; onChange: (v: string) => void }) {
  return (
    <Select label={label} name={name} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Choose a document</option>
      {docs.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
    </Select>
  );
}

function useQueued() {
  const router = useRouter();
  const queryClient = useQueryClient();
  return (r: { artifactId: string }) => {
    queryClient.invalidateQueries({ queryKey: ["artifacts"] });
    router.push(`/ai-tools/${r.artifactId}`);
  };
}

function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  return <p role="alert" className="text-sm text-red-600">{error instanceof ApiError ? error.message : "Something went wrong."}</p>;
}

function SummarizeCard({ ws, docs, initial }: { ws: string; docs: DocumentItem[]; initial: string }) {
  const [doc, setDoc] = useState(initial);
  const [mode, setMode] = useState<"short" | "detailed">("short");
  const run = useMutation({ mutationFn: () => summarize(ws, { documentId: doc }, mode), onSuccess: useQueued() });
  return (
    <Card className="space-y-3">
      <h2 className="font-medium">Summarize</h2>
      <DocSelect label="Document" name="summary-doc" docs={docs} value={doc} onChange={setDoc} />
      <Select label="Length" name="summary-mode" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
        <option value="short">Short</option>
        <option value="detailed">Detailed</option>
      </Select>
      <Button onClick={() => run.mutate()} disabled={!doc || run.isPending}>Summarize</Button>
      <ErrorText error={run.error} />
    </Card>
  );
}

function ExtractCard({ ws, docs, initial }: { ws: string; docs: DocumentItem[]; initial: string }) {
  const [doc, setDoc] = useState(initial);
  const [preset, setPreset] = useState<ExtractionPreset>("action_items");
  const run = useMutation({ mutationFn: () => extract(ws, { documentId: doc }, preset), onSuccess: useQueued() });
  return (
    <Card className="space-y-3">
      <h2 className="font-medium">Extract</h2>
      <DocSelect label="Document" name="extract-doc" docs={docs} value={doc} onChange={setDoc} />
      <Select label="What to find" name="extract-preset" value={preset} onChange={(e) => setPreset(e.target.value as ExtractionPreset)}>
        <option value="action_items">Action items</option>
        <option value="key_dates">Key dates</option>
        <option value="contacts">Contacts</option>
      </Select>
      <Button onClick={() => run.mutate()} disabled={!doc || run.isPending}>Extract</Button>
      <ErrorText error={run.error} />
    </Card>
  );
}

function RevisionSelect({ ws, docId, label, name, value, onChange }: { ws: string; docId: string; label: string; name: string; value: string; onChange: (v: string) => void }) {
  const revs = useQuery({ queryKey: ["revisions", ws, docId], queryFn: () => listRevisions(ws, docId), enabled: Boolean(docId) });
  return (
    <Select label={label} name={name} value={value} onChange={(e) => onChange(e.target.value)} disabled={!docId}>
      <option value="">Current version</option>
      {revs.data?.filter((r) => r.status === "ready").map((r) => <option key={r.id} value={r.id}>v{r.revisionNo} · {formatDate(r.createdAt)}</option>)}
    </Select>
  );
}

function CompareCard({ ws, docs, initial }: { ws: string; docs: DocumentItem[]; initial: string }) {
  const [left, setLeft] = useState({ doc: initial, rev: "" });
  const [right, setRight] = useState({ doc: initial, rev: "" });
  const [focus, setFocus] = useState("");
  const run = useMutation({
    mutationFn: () =>
      compare(ws, { documentId: left.doc, revisionId: left.rev || undefined }, { documentId: right.doc, revisionId: right.rev || undefined }, focus),
    onSuccess: useQueued(),
  });
  return (
    <Card className="space-y-3">
      <h2 className="font-medium">Compare</h2>
      <DocSelect label="Left document" name="left-doc" docs={docs} value={left.doc} onChange={(doc) => setLeft({ doc, rev: "" })} />
      <RevisionSelect ws={ws} docId={left.doc} label="Left version" name="left-rev" value={left.rev} onChange={(rev) => setLeft({ ...left, rev })} />
      <DocSelect label="Right document" name="right-doc" docs={docs} value={right.doc} onChange={(doc) => setRight({ doc, rev: "" })} />
      <RevisionSelect ws={ws} docId={right.doc} label="Right version" name="right-rev" value={right.rev} onChange={(rev) => setRight({ ...right, rev })} />
      <Field label="Focus (optional)" name="focus" value={focus} maxLength={200} onChange={(e) => setFocus(e.target.value)} />
      <Button onClick={() => run.mutate()} disabled={!left.doc || !right.doc || run.isPending}>Compare</Button>
      <ErrorText error={run.error} />
    </Card>
  );
}

function ArtifactList({ ws }: { ws: string }) {
  const artifacts = useQuery({
    queryKey: ["artifacts", ws],
    queryFn: () => listArtifacts(ws),
    refetchInterval: (q) => (q.state.data?.some((a) => a.state === "pending") ? 3000 : false),
  });
  return (
    <Card>
      <h2 className="mb-3 font-medium">Saved outputs</h2>
      {artifacts.data?.length === 0 && <p className="text-sm text-slate-600">Nothing yet. Outputs you create appear here; only you can see them.</p>}
      <ul className="divide-y divide-slate-100">
        {artifacts.data?.map((a) => (
          <li key={a.id} className="flex items-center justify-between py-2 text-sm">
            <Link href={`/ai-tools/${a.id}`} className="font-medium text-indigo-700 hover:underline">{a.title}</Link>
            <span className="text-slate-500">
              {TYPE_LABEL[a.type]} · {a.state === "pending" ? "working…" : a.state}{a.outdated ? " · newer version exists" : ""} · {formatDate(a.createdAt)}
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
