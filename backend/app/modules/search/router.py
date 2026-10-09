from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pymongo.database import Database

from app.ai.retrieval.scope import resolve_scope
from app.ai.retrieval.service import MAX_QUERY_CHARS, MAX_RESULTS, embedding_model, retrieve
from app.core.dependencies import MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.shared.responses import envelope
from app.shared.utils import parse_oid

router = APIRouter(prefix="/workspaces/{workspaceId}/search", tags=["search"])
EXCERPT_CHARS = 400


@router.get("")
def search(
    request: Request,
    q: str = Query(min_length=1, max_length=MAX_QUERY_CHARS),
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid",
    folderId: str | None = None,
    collectionId: str | None = None,
    documentId: str | None = None,
    limit: int = Query(default=10, ge=1, le=MAX_RESULTS),
    ctx: WorkspaceContext = Depends(MEMBER),
    db: Database = Depends(get_db),
):
    scope = resolve_scope(
        db, ctx,
        document_ids=[parse_oid(documentId, "Document")] if documentId else None,
        collection_id=collectionId, folder_id=folderId, embedding_model=embedding_model(),
    )
    result = retrieve(db, ctx, scope, q, mode, limit)
    items = [
        {
            "chunkId": c["_id"],
            "documentId": c["documentId"],
            "revisionId": c["revisionId"],
            "title": scope.titles.get(c["documentId"]),
            "excerpt": c["text"][:EXCERPT_CHARS] + ("…" if len(c["text"]) > EXCERPT_CHARS else ""),
            "heading": c.get("heading"),
            "locator": c["locator"],
            "ordinal": c["ordinal"],
            "score": round(float(c.get("score", 0.0)), 6),
        }
        for c in result.chunks
    ]
    return envelope(request, {"results": items, "mode": result.mode, "notice": result.notice})
