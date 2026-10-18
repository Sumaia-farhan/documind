"""Bounded structured workflows: summarization, comparison and extraction.

Each one reads only revisions the requester may read, labels every passage it sends (S1, L1, R1 ...),
validates the model's JSON against a schema (one retry), and keeps only claims whose citations are real.
"""

import json
import re
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError
from pymongo.database import Database

from app.ai.prompts.system_prompts import ASSISTANT_SYSTEM_PROMPT, evidence_block
from app.ai.providers.base import ProviderUnavailable, get_provider
from app.ai.schemas.workflows import (
    PRESETS,
    Comparison,
    SummaryBatch,
    SummaryFinal,
    extraction_format,
    response_format,
)

BATCH_CHUNKS = 6
MAX_BATCHES = 8  # => at most 48 passages per summary/extraction
COMPARE_CHUNKS = 24  # per side


class WorkflowError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Run:
    """Collects labelled evidence and token usage for one workflow."""

    sources: dict[str, dict] = field(default_factory=dict)  # label -> chunk
    usage: dict = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0})
    model: str | None = None

    def label(self, prefix: str, chunk: dict) -> str:
        label = f"{prefix}{sum(1 for k in self.sources if k[0] == prefix) + 1}"
        self.sources[label] = chunk
        return label

    def ask(self, prompt: str, name: str, schema: type[BaseModel], fmt: dict | None = None) -> BaseModel:
        provider = get_provider()
        messages = [{"role": "system", "content": ASSISTANT_SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
        for _attempt in range(2):  # retry malformed output once, then fail gracefully
            resp = provider.chat(messages, response_format=fmt or response_format(name, schema))
            self.model = resp["model"]
            for k in ("prompt_tokens", "completion_tokens"):
                self.usage[k] += int(resp["usage"].get(k, 0) or 0)
            self.usage["cost"] += float(resp["usage"].get("cost", 0) or 0)
            try:
                return schema.model_validate_json(_strip_fences(resp["content"] or ""))
            except ValidationError:
                messages.append({"role": "assistant", "content": resp["content"] or ""})
                messages.append({"role": "user", "content": "That was not valid JSON for the schema. Reply with JSON only."})
        raise WorkflowError("INVALID_MODEL_OUTPUT")

    def citations(self, labels: list[str], allowed_prefix: str | None = None) -> list[str]:
        """Keep only labels this run issued (and, for comparisons, from the right side)."""
        out = []
        for label in labels:
            if label in self.sources and (allowed_prefix is None or label.startswith(allowed_prefix)) and label not in out:
                out.append(label)
        return out

    def citation_records(self) -> list[dict]:
        return [
            {"label": label, "documentId": c["documentId"], "revisionId": c["revisionId"], "chunkId": c["_id"],
             "locator": c["locator"]}
            for label, c in self.sources.items()
        ]


def _strip_fences(text: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())


def _block(run: Run, prefix: str, chunk: dict, title: str) -> str:
    return evidence_block(run.label(prefix, chunk), title, chunk["locator"], chunk["text"])


def published_chunks(db: Database, revision: dict, limit: int) -> tuple[list[dict], int]:
    query = {"revisionId": revision["_id"], "generationId": revision.get("generationId")}
    total = db.document_chunks.count_documents(query)
    chunks = list(db.document_chunks.find(query, {"embedding": 0}).sort("ordinal", 1).limit(limit))
    return chunks, total


def _coverage(chunks: list[dict], total: int) -> dict:
    if not chunks:
        return {"complete": False, "processedChunks": 0, "totalChunks": total, "processedRange": None}
    first, last = chunks[0]["locator"], chunks[-1]["locator"]
    return {"complete": len(chunks) == total, "processedChunks": len(chunks), "totalChunks": total,
            "processedRange": {"kind": first["kind"], "start": first["start"], "end": last["end"]}}


def summarize(db: Database, revision: dict, title: str, mode: str) -> tuple[dict, Run]:
    run = Run()
    chunks, total = published_chunks(db, revision, BATCH_CHUNKS * MAX_BATCHES)
    if not chunks:
        raise WorkflowError("NO_INDEXED_TEXT")
    points: list[dict] = []
    for i in range(0, len(chunks), BATCH_CHUNKS):  # map
        blocks = "\n\n".join(_block(run, "S", c, title) for c in chunks[i : i + BATCH_CHUNKS])
        batch = run.ask(f"{blocks}\n\nList the main points of these excerpts. Cite labels for every point.",
                        "summary_batch", SummaryBatch)
        for p in batch.points:
            cites = run.citations(p.citations)
            if cites:
                points.append({"text": p.text, "citations": cites})
    if not points:
        raise WorkflowError("NO_SUPPORTED_POINTS")
    listing = "\n".join(f"- {p['text']} [{p['citations'][0]}]" for p in points)
    length = "3-5 sentences" if mode == "short" else "2-4 paragraphs"
    final = run.ask(f"Points from the document, each with its source label:\n{listing}\n\n"
                    f"Write an overview of {length} and up to 12 key points. Keep each claim's label.",
                    "summary_final", SummaryFinal)
    key_points = [{"text": p.text, "citations": c} for p in final.keyPoints if (c := run.citations(p.citations))]
    overview = _clean_labels(final.overview, set(run.sources))
    coverage = _coverage(chunks, total)
    return {"overview": overview, "keyPoints": key_points or points[:12], "coverage": coverage,
            "label": "Complete summary" if coverage["complete"] else
                     f"Partial summary: first {coverage['processedChunks']} of {coverage['totalChunks']} passages"}, run


def compare(db: Database, left: dict, right: dict, titles: tuple[str, str], focus: str | None) -> tuple[dict, Run]:
    run = Run()
    lchunks, ltotal = published_chunks(db, left, COMPARE_CHUNKS)
    rchunks, rtotal = published_chunks(db, right, COMPARE_CHUNKS)
    if not lchunks or not rchunks:
        raise WorkflowError("NO_INDEXED_TEXT")
    blocks = "\n\n".join([*(_block(run, "L", c, titles[0]) for c in lchunks), *(_block(run, "R", c, titles[1]) for c in rchunks)])
    focus_line = f" Focus on: {focus}." if focus else ""
    result = run.ask(
        f"{blocks}\n\nCompare the LEFT document (labels L#) with the RIGHT document (labels R#).{focus_line} "
        "For each key topic say whether they agree, differ, or only one side covers it. Cite L labels on the left "
        "side and R labels on the right side; use null for a side with no evidence.",
        "comparison", Comparison)
    topics = []
    for t in result.topics:
        lside = {"text": t.left.text, "citations": c} if t.left and (c := run.citations(t.left.citations, "L")) else None
        rside = {"text": t.right.text, "citations": c} if t.right and (c := run.citations(t.right.citations, "R")) else None
        if not lside and not rside:
            continue  # nothing verifiable: drop rather than show an unsupported claim
        relation = t.relation if lside and rside else ("only_left" if lside else "only_right")
        topics.append({"topic": t.topic, "relation": relation, "left": lside, "right": rside})
    return {"overview": _clean_labels(result.overview, set(run.sources)), "topics": topics,
            "coverage": {"left": _coverage(lchunks, ltotal), "right": _coverage(rchunks, rtotal)}}, run


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().casefold()


def extract(db: Database, revision: dict, title: str, preset: str) -> tuple[dict, Run]:
    item_model, verbatim, instruction = PRESETS[preset]
    run = Run()
    chunks, total = published_chunks(db, revision, BATCH_CHUNKS * MAX_BATCHES)
    if not chunks:
        raise WorkflowError("NO_INDEXED_TEXT")
    items: list[dict] = []
    seen: set[str] = set()
    for i in range(0, len(chunks), BATCH_CHUNKS):
        blocks = "\n\n".join(_block(run, "S", c, title) for c in chunks[i : i + BATCH_CHUNKS])
        raw = run.ask(f"{blocks}\n\n{instruction} Use null for anything not stated. Give the evidence labels for each item.",
                      f"extract_{preset}", _ExtractionEnvelope, extraction_format(preset))
        for entry in raw.items:
            try:
                item = item_model.model_validate(entry).model_dump()
            except ValidationError:
                continue
            labels = run.citations(item.pop("evidence"))
            if not labels:
                continue
            cited_text = _norm(" ".join(run.sources[label]["text"] for label in labels))
            # Exact fields (names, emails, dates...) must literally appear in the cited text, else they become null.
            for f in verbatim:
                if item.get(f) and _norm(item[f]) not in cited_text:
                    item[f] = None
            if all(v is None for v in item.values()):
                continue
            key = json.dumps(item, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            items.append({**item, "evidence": labels})
    return {"preset": preset, "items": items, "coverage": _coverage(chunks, total)}, run


class _ExtractionEnvelope(BaseModel):
    items: list[dict]


def _clean_labels(text: str, known: set[str]) -> str:
    return re.sub(r"\[([A-Z]\d{1,3})\]", lambda m: m.group(0) if m.group(1) in known else "", text).strip()


__all__ = ["WorkflowError", "summarize", "compare", "extract", "ProviderUnavailable"]
