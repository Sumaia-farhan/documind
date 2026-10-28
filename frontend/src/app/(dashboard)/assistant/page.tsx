"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { RequireWorkspace } from "@/components/shared/require-workspace";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { archiveConversation, askAssistant, askResearch, createConversation, listConversations, listMessages } from "@/features/assistant";
import { listCollections } from "@/features/collections";
import { ApiError } from "@/lib/api-client";
import { describeLocator, sourceHref } from "@/lib/locator";
import { useWorkspace } from "@/providers/workspace-provider";
import type { ChatAnswer, Citation, Message } from "@/types/api";

export default function AssistantPage() {
  const { workspace } = useWorkspace();
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Assistant</h1>
      <RequireWorkspace>
        {(ws) =>
          workspace?.aiEnabled ? (
            <Assistant ws={ws} />
          ) : (
            <Card>
              <p className="text-sm text-slate-700">
                AI features are off for this workspace. {workspace?.role === "owner"
                  ? <>Turn them on in <Link href="/settings" className="text-indigo-600 hover:underline">Members &amp; settings</Link>.</>
                  : "Ask the workspace owner to turn them on."}
              </p>
            </Card>
          )
        }
      </RequireWorkspace>
    </div>
  );
}

type Turn = { id: string; role: "user" | "assistant"; text: string; citations: Citation[]; insufficient?: boolean; redacted?: boolean };

function fromMessage(m: Message): Turn {
  // Stored messages carry citation ids only; evidence cards for them show the locator and a source link.
  return { id: m.id, role: m.role, text: m.text, redacted: m.redacted, insufficient: m.insufficientEvidence,
    citations: m.citations.map((c) => ({ ...c, title: "Source", excerpt: "" })) };
}

function Assistant({ ws }: { ws: string }) {
  const queryClient = useQueryClient();
  const conversations = useQuery({ queryKey: ["conversations", ws], queryFn: () => listConversations(ws) });
  const collections = useQuery({ queryKey: ["collections", ws], queryFn: () => listCollections(ws) });
  const [activeId, setActiveId] = useState<string | null>(null);
  const [scopeCollection, setScopeCollection] = useState("");
  const active = activeId ?? conversations.data?.[0]?.id ?? null;

  const create = useMutation({
    mutationFn: () => createConversation(ws, scopeCollection ? { collectionId: scopeCollection } : {}),
    onSuccess: (c) => {
      setActiveId(c.id);
      queryClient.invalidateQueries({ queryKey: ["conversations", ws] });
    },
  });
  const archive = useMutation({
    mutationFn: (id: string) => archiveConversation(ws, id),
    onSuccess: () => {
      setActiveId(null);
      queryClient.invalidateQueries({ queryKey: ["conversations", ws] });
    },
  });

  return (
    <div className="grid gap-6 lg:grid-cols-[16rem_1fr]">
      <Card className="space-y-3">
        <Select label="New chat scope" name="scope" value={scopeCollection} onChange={(e) => setScopeCollection(e.target.value)}>
          <option value="">All my documents</option>
          {collections.data?.map((c) => <option key={c.id} value={c.id}>Collection: {c.name}</option>)}
        </Select>
        <Button className="w-full" onClick={() => create.mutate()} disabled={create.isPending}>New conversation</Button>
        <ul className="space-y-1" aria-label="Conversations">
          {conversations.data?.map((c) => (
            <li key={c.id} className="flex items-center gap-1">
              <button onClick={() => setActiveId(c.id)} aria-current={c.id === active ? "true" : undefined}
                className={`flex-1 truncate rounded-md px-2 py-1.5 text-left text-sm ${c.id === active ? "bg-indigo-50 text-indigo-700" : "hover:bg-slate-100"}`}>
                {c.title}
              </button>
              <button aria-label={`Archive ${c.title}`} className="px-1 text-slate-400 hover:text-red-600"
                onClick={() => window.confirm("Archive this conversation?") && archive.mutate(c.id)}>×</button>
            </li>
          ))}
        </ul>
      </Card>
      {active ? <Chat key={active} ws={ws} conversationId={active} /> : (
        <Card><p className="text-sm text-slate-600">Start a conversation to ask questions about your documents.</p></Card>
      )}
    </div>
  );
}

function Chat({ ws, conversationId }: { ws: string; conversationId: string }) {
  const queryClient = useQueryClient();
  const history = useQuery({ queryKey: ["messages", ws, conversationId], queryFn: () => listMessages(ws, conversationId) });
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [research, setResearch] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (history.data) setTurns(history.data.map(fromMessage));
  }, [history.data]);
  // Braces matter: newer browsers return a Promise from scrollIntoView, and React would call it as a cleanup.
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns]);

  const ask = useMutation({
    mutationFn: (message: string) =>
      research
        ? askResearch(ws, { conversationId, question: message, requestId: crypto.randomUUID() })
        : askAssistant(ws, { conversationId, message, requestId: crypto.randomUUID() }),
    onMutate: (message) => setTurns((t) => [...t, { id: `local-${Date.now()}`, role: "user", text: message, citations: [] }]),
    onSuccess: (a: ChatAnswer) => {
      setTurns((t) => [...t, { id: a.messageId, role: "assistant", text: a.answer, citations: a.citations, insufficient: a.insufficientEvidence }]);
      queryClient.invalidateQueries({ queryKey: ["conversations", ws] });
    },
  });

  return (
    <Card className="flex min-h-[28rem] flex-col">
      <div className="flex-1 space-y-4 overflow-y-auto" aria-live="polite">
        {turns.length === 0 && !history.isLoading && (
          <p className="text-sm text-slate-500">Ask a question. Answers come only from your documents and cite their sources.</p>
        )}
        {turns.map((t) => (
          <div key={t.id} className={t.role === "user" ? "ml-auto max-w-[80%] rounded-lg bg-indigo-600 px-4 py-2 text-sm text-white" : "max-w-[90%] space-y-2"}>
            {t.role === "user" ? t.text : (
              <>
                <p className={`whitespace-pre-line text-sm ${t.insufficient || t.redacted ? "text-slate-600 italic" : "text-slate-800"}`}>{t.text}</p>
                {t.citations.length > 0 && (
                  <ul className="grid gap-2 sm:grid-cols-2" aria-label="Sources">
                    {t.citations.map((c) => (
                      <li key={c.label} className="rounded-md border border-slate-200 bg-slate-50 p-2 text-xs">
                        <Link href={sourceHref(c)} className="font-medium text-indigo-700 hover:underline">
                          [{c.label}] {c.title} · {describeLocator(c.locator)}
                        </Link>
                        {c.excerpt && <p className="mt-1 line-clamp-3 text-slate-600">{c.excerpt}</p>}
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        ))}
        {ask.isPending && <p role="status" className="text-sm text-slate-500">Searching your documents…</p>}
        <div ref={endRef} />
      </div>
      {ask.error && <p role="alert" className="mt-2 text-sm text-red-600">{ask.error instanceof ApiError ? ask.error.message : "The assistant is unavailable."}</p>}
      <form className="mt-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); const m = draft.trim(); if (m) { setDraft(""); ask.mutate(m); } }}>
        <label htmlFor="chat-input" className="sr-only">Your question</label>
        <input id="chat-input" value={draft} maxLength={4000} onChange={(e) => setDraft(e.target.value)} placeholder="Ask about your documents…"
          className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm" />
        <Button type="submit" disabled={ask.isPending || !draft.trim()}>Ask</Button>
      </form>
      <label className="mt-2 flex items-center gap-2 text-xs text-slate-600">
        <input type="checkbox" checked={research} onChange={(e) => setResearch(e.target.checked)} />
        Research mode: break the question into parts and search across several documents (slower)
      </label>
    </Card>
  );
}
