import type { DocumentStatus } from "@/types/api";

const STYLES: Record<DocumentStatus, string> = {
  uploaded: "bg-slate-100 text-slate-700",
  parsing: "bg-amber-100 text-amber-800",
  indexing: "bg-amber-100 text-amber-800",
  ready: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium capitalize ${STYLES[status]}`}>{status}</span>;
}
