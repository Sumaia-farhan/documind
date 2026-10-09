"""Read-only tools the assistant may call. Workspace and user are injected server-side, never by the model."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pymongo.database import Database

from app.ai.retrieval.scope import Scope
from app.ai.retrieval.service import retrieve
from app.core.dependencies import WorkspaceContext


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=1000)
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid"
    limit: int = Field(default=6, ge=1, le=20)


class RetrieveDocumentArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documentId: str


class RetrieveChunksArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documentId: str
    ordinalStart: int = Field(default=0, ge=0)
    limit: int = Field(default=4, ge=1, le=8)


@dataclass
class ToolContext:
    db: Database
    ctx: WorkspaceContext
    scope: Scope
    register: Callable[[dict], str]  # stores a chunk as evidence and returns its server-owned label


def _evidence_lines(tc: ToolContext, chunks: list[dict]) -> list[dict]:
    return [
        {"label": tc.register(c), "document": tc.scope.titles.get(c["documentId"]), "locator": c["locator"],
         "text": c["text"]}
        for c in chunks
    ]


def _doc_in_scope(tc: ToolContext, document_id: str) -> ObjectId | None:
    if not ObjectId.is_valid(document_id):
        return None
    oid = ObjectId(document_id)
    return oid if oid in tc.scope.titles else None


def search_documents(tc: ToolContext, args: SearchArgs) -> dict:
    result = retrieve(tc.db, tc.ctx, tc.scope, args.query, args.mode, args.limit)
    return {"mode": result.mode, "results": _evidence_lines(tc, result.chunks)}


def retrieve_document(tc: ToolContext, args: RetrieveDocumentArgs) -> dict:
    oid = _doc_in_scope(tc, args.documentId)
    if oid is None:
        return {"error": "document not found"}
    rev_id = next(r for r, (d, _) in tc.scope.pairs.items() if d == oid)
    rev = tc.db.document_revisions.find_one({"_id": rev_id}, {"originalName": 1, "revisionNo": 1, "chunkCount": 1})
    return {"documentId": str(oid), "title": tc.scope.titles[oid], "revisionNo": rev["revisionNo"],
            "chunkCount": rev["chunkCount"]}


def retrieve_document_chunks(tc: ToolContext, args: RetrieveChunksArgs) -> dict:
    oid = _doc_in_scope(tc, args.documentId)
    if oid is None:
        return {"error": "document not found"}
    rev_id, (_, generation) = next((r, p) for r, p in tc.scope.pairs.items() if p[0] == oid)
    chunks = list(tc.db.document_chunks.find(
        {"revisionId": rev_id, "generationId": generation, "ordinal": {"$gte": args.ordinalStart}},
        {"embedding": 0},
    ).sort("ordinal", 1).limit(args.limit))
    return {"results": _evidence_lines(tc, chunks)}


TOOLS: dict[str, tuple[type[BaseModel], Callable, str]] = {
    "search_documents": (SearchArgs, search_documents,
                         "Search the user's authorised documents. Returns labelled excerpts to cite."),
    "retrieve_document": (RetrieveDocumentArgs, retrieve_document,
                          "Get metadata (title, version, size) for one document in scope."),
    "retrieve_document_chunks": (RetrieveChunksArgs, retrieve_document_chunks,
                                 "Read consecutive excerpts of one document in scope, in order."),
}


def tool_schemas() -> list[dict]:
    return [
        {"type": "function", "function": {"name": name, "description": desc, "parameters": model.model_json_schema()}}
        for name, (model, _, desc) in TOOLS.items()
    ]


def run_tool(tc: ToolContext, name: str, raw_args: str) -> dict:
    """Validate and execute one tool call. Unknown tools and bad arguments are refused, not guessed."""
    if name not in TOOLS:
        return {"error": f"tool '{name}' is not allowed"}
    model, fn, _ = TOOLS[name]
    try:
        args = model.model_validate_json(raw_args or "{}")
    except ValidationError as err:
        return {"error": "invalid arguments", "details": err.errors(include_url=False, include_context=False)}
    return fn(tc, args)
