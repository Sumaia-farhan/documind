"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { archiveArtifact, downloadExport, getArtifact } from "@/features/ai-tools";
import { describeLocator, sourceHref } from "@/lib/locator";
import type { Artifact, Citation, CitedText, ComparisonOutput, Coverage, ExtractionOutput, SummaryOutput } from "@/types/api";

const ERRORS: Record<string, string> = {
  ACCESS_REVOKED: "You no longer have access to one of the sources.",
  AI_DISABLED: "AI was turned off for this workspace before the output was ready.",
  INVALID_MODEL_OUTPUT: "The AI returned something we could not verify, so nothing was saved. Try again.",
  NO_SUPPORTED_POINTS: "No statement could be tied to the document text, so nothing was saved.",
  NO_INDEXED_TEXT: "The document has no indexed text.",
  PROVIDER_UNAVAILABLE: "The AI provider was unavailable. Try again later.",
};

export default function ArtifactPage() {
  const { id } = useParams<{ id: string }>();
  return <RequireWorkspace>{(ws) => <ArtifactView ws={ws} id={id} />}</RequireWorkspace>;
}

function ArtifactView({ ws, id }: { ws: string; id: string }) {
  const router = useRouter();
  const [exportError, setExportError] = useState(false);
  const art = useQuery({
    queryKey: ["artifact", ws, id],
    queryFn: () => getArtifact(ws, id),
    refetchInterval: (q) => (q.state.data?.state === "pending" ? 2000 : false),
  });
  const archive = useMutation({ mutationFn: () => archiveArtifact(ws, id), onSuccess: () => router.push("/ai-tools") });

  if (art.isLoading) return <p role="status" className="text-sm text-slate-500">Loading…</p>;
  if (!art.data) return <p role="alert" className="text-sm text-red-600">This output is not available. Its sources may no longer be shared with you.</p>;
  const a = art.data;
  const cites = new Map(a.citations.map((c) => [c.label, c]));

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <Link href="/ai-tools" className="text-sm text-indigo-600 hover:underline">← AI tools</Link>
          <h1 className="text-2xl font-semibold">{a.title}</h1>
          {a.outdated && <p className="text-sm text-amber-700">A newer version of a source exists; this output describes the older one.</p>}
        </div>
        {a.state === "ready" && (
          <div className="flex gap-2">
            <Button onClick={() => downloadExport(ws, id).catch(() => setExportError(true))}>
              Export {a.type === "extraction" ? "JSON" : "Markdown"}
            </Button>
            <Button variant="ghost" onClick={() => window.confirm("Archive this output?") && archive.mutate()}>Archive</Button>
          </div>
        )}
      </div>
      {exportError && <p role="alert" className="text-sm text-red-600">Export failed.</p>}

      {a.state === "pending" && <Card><p role="status" className="text-sm text-slate-600">Working on it… this page updates by itself.</p></Card>}
      {a.state === "failed" && <Card><p role="alert" className="text-sm text-red-700">{ERRORS[a.errorCode ?? ""] ?? "This output could not be created."}</p></Card>}
      {a.state === "ready" && a.output && <Output artifact={a} cites={cites} />}
      {a.state === "ready" && <Sources citations={a.citations} />}
    </div>
  );
}

function Output({ artifact, cites }: { artifact: Artifact; cites: Map<string, Citation> }) {
  if (artifact.type === "summary") {
    const o = artifact.output as SummaryOutput;
    return (
      <Card className="space-y-4">
        <CoverageNote coverage={o.coverage} label={o.label} />
        <p className="whitespace-pre-line text-sm text-slate-800">{o.overview}</p>
        <h2 className="font-medium">Key points</h2>
        <ul className="list-disc space-y-2 pl-5 text-sm">
          {o.keyPoints.map((p, i) => <li key={i}>{p.text} <Labels item={p} cites={cites} /></li>)}
        </ul>
      </Card>
    );
  }
  if (artifact.type === "comparison") {
    const o = artifact.output as ComparisonOutput;
    const relation = { agree: "Agree", differ: "Differ", only_left: "Only left", only_right: "Only right" };
    return (
      <Card className="space-y-4">
        <p className="text-sm text-slate-800">{o.overview}</p>
        <p className="text-xs text-slate-500">
          Left: {o.coverage.left.processedChunks}/{o.coverage.left.totalChunks} passages · Right: {o.coverage.right.processedChunks}/{o.coverage.right.totalChunks} passages
        </p>
        {o.topics.length === 0 && <p className="text-sm text-slate-600">No differences or agreements could be tied to the text.</p>}
        <table className="w-full text-left text-sm">
          <thead><tr className="text-slate-500"><th className="py-2">Topic</th><th>Left</th><th>Right</th></tr></thead>
          <tbody className="divide-y divide-slate-100 align-top">
            {o.topics.map((t, i) => (
              <tr key={i}>
                <td className="py-2 pr-3 font-medium">{t.topic}<p className="text-xs font-normal text-slate-500">{relation[t.relation]}</p></td>
                <td className="py-2 pr-3">{t.left ? <>{t.left.text} <Labels item={t.left} cites={cites} /></> : <span className="text-slate-400">Not covered</span>}</td>
                <td className="py-2">{t.right ? <>{t.right.text} <Labels item={t.right} cites={cites} /></> : <span className="text-slate-400">Not covered</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    );
  }
  const o = artifact.output as ExtractionOutput;
  const columns = o.items.length ? Object.keys(o.items[0]).filter((k) => k !== "evidence") : [];
  return (
    <Card className="space-y-4">
      <CoverageNote coverage={o.coverage} label={o.coverage.complete ? "Whole document checked" : "Partial: only the first passages were checked"} />
      {o.items.length === 0 ? <p className="text-sm text-slate-600">Nothing of this kind was found in the document.</p> : (
        <table className="w-full text-left text-sm">
          <thead><tr className="text-slate-500">{columns.map((c) => <th key={c} className="py-2 capitalize">{c}</th>)}<th>Evidence</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {o.items.map((item, i) => (
              <tr key={i}>
                {columns.map((c) => <td key={c} className="py-2 pr-3">{item[c] ?? <span className="text-slate-400">unknown</span>}</td>)}
                <td><Labels item={{ citations: item.evidence }} cites={cites} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

function CoverageNote({ coverage, label }: { coverage: Coverage; label: string }) {
  return (
    <p className={`rounded-md px-3 py-2 text-xs ${coverage.complete ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>
      {label} ({coverage.processedChunks} of {coverage.totalChunks} passages{coverage.processedRange ? `, ${describeLocator(coverage.processedRange)}` : ""})
    </p>
  );
}

function Labels({ item, cites }: { item: Pick<CitedText, "citations">; cites: Map<string, Citation> }) {
  return (
    <>
      {item.citations.map((label) => {
        const c = cites.get(label);
        return c ? (
          <Link key={label} href={sourceHref(c)} title={`${c.title}, ${describeLocator(c.locator)}`}
            className="mr-1 rounded bg-indigo-50 px-1 text-xs font-medium text-indigo-700 hover:underline">{label}</Link>
        ) : null;
      })}
    </>
  );
}

function Sources({ citations }: { citations: Citation[] }) {
  return (
    <Card>
      <h2 className="mb-3 font-medium">Sources</h2>
      <ul className="space-y-2 text-sm">
        {citations.map((c) => (
          <li key={c.label}>
            <Link href={sourceHref(c)} className="font-medium text-indigo-700 hover:underline">[{c.label}] {c.title} · {describeLocator(c.locator)}</Link>
            <p className="line-clamp-2 text-slate-600">{c.excerpt}</p>
          </li>
        ))}
      </ul>
    </Card>
  );
}
