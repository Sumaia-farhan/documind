"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Card } from "@/components/ui/card";
import { describeLocator } from "@/lib/locator";
import type { DocumentDetail } from "@/types/api";
import { listChunks, revisionBlobUrl } from "../services/document-service";

/** PDF: the browser's own viewer at the cited page. DOCX/TXT: the indexed text, with the cited passage highlighted. */
export function DocumentPreview({ ws, doc, revisionId, page, chunkId }: {
  ws: string; doc: DocumentDetail; revisionId: string; page?: number; chunkId?: string;
}) {
  return (
    <Card>
      <h2 className="mb-3 font-medium">Preview</h2>
      {doc.fileType === "pdf"
        ? <PdfPreview ws={ws} docId={doc.id} revisionId={revisionId} page={page} />
        : <TextPreview ws={ws} docId={doc.id} revisionId={revisionId} chunkId={chunkId} />}
    </Card>
  );
}

function PdfPreview({ ws, docId, revisionId, page }: { ws: string; docId: string; revisionId: string; page?: number }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let blobUrl: string | null = null;
    revisionBlobUrl(ws, docId, revisionId)
      .then((u) => { blobUrl = u; setUrl(u); })
      .catch(() => setFailed(true));
    return () => { if (blobUrl) URL.revokeObjectURL(blobUrl); };
  }, [ws, docId, revisionId]);

  if (failed) return <p role="alert" className="text-sm text-red-600">The preview could not be loaded. Use Download instead.</p>;
  if (!url) return <p role="status" className="text-sm text-slate-500">Loading preview…</p>;
  return <iframe key={page} title="PDF preview" src={`${url}#page=${page ?? 1}`} className="h-[70vh] w-full rounded-md border border-slate-200" />;
}

function TextPreview({ ws, docId, revisionId, chunkId }: { ws: string; docId: string; revisionId: string; chunkId?: string }) {
  const chunks = useQuery({
    queryKey: ["chunks", ws, docId, revisionId],
    queryFn: async () => (await listChunks(ws, docId, revisionId, 0, 50)),
  });
  const target = useRef<HTMLLIElement>(null);
  useEffect(() => {
    target.current?.scrollIntoView({ block: "center" });
  }, [chunks.data, chunkId]);

  if (chunks.isLoading) return <p role="status" className="text-sm text-slate-500">Loading text…</p>;
  if (!chunks.data?.data.length) return <p className="text-sm text-slate-600">No indexed text yet. It appears once processing finishes.</p>;
  const total = chunks.data.meta?.total ?? chunks.data.data.length;
  return (
    <>
      <ol className="max-h-[70vh] space-y-3 overflow-y-auto">
        {chunks.data.data.map((c) => {
          const hit = c.id === chunkId;
          return (
            <li key={c.id} ref={hit ? target : undefined}
              className={`rounded-md p-3 text-sm ${hit ? "bg-amber-50 ring-2 ring-amber-300" : "bg-slate-50"}`}>
              <p className="mb-1 text-xs text-slate-500">{describeLocator(c.locator)}{c.heading ? ` · ${c.heading}` : ""}</p>
              <p className="whitespace-pre-line text-slate-800">{c.text}</p>
            </li>
          );
        })}
      </ol>
      {total > chunks.data.data.length && (
        <p className="mt-2 text-xs text-slate-500">Showing the first {chunks.data.data.length} of {total} passages. Download the file for the rest.</p>
      )}
    </>
  );
}
