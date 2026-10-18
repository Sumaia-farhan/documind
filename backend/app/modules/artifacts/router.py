from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pymongo.database import Database

from app.core.dependencies import MEMBER, OWNER, WorkspaceContext
from app.core.exceptions import AppError
from app.database.connection import get_db
from app.modules.artifacts import service
from app.modules.artifacts.schemas import CompareIn, ExtractIn, SummarizeIn
from app.shared.responses import envelope

# Viewers may create private, read-only analyses of documents they can read.
router = APIRouter(prefix="/workspaces/{workspaceId}/ai", tags=["ai-workflows"])


@router.post("/summarize", status_code=202)
def summarize(body: SummarizeIn, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    doc, rev = service.resolve_source(db, ctx, body.documentId, body.revisionId)
    title = f"Summary of {doc['title']} (v{rev['revisionNo']})"
    return envelope(request, service.create(db, ctx, "summary", [(doc, rev)], {"mode": body.mode}, body.requestId, title))


@router.post("/compare", status_code=202)
def compare(body: CompareIn, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    left = service.resolve_source(db, ctx, body.left.documentId, body.left.revisionId)
    right = service.resolve_source(db, ctx, body.right.documentId, body.right.revisionId)
    if left[1]["_id"] == right[1]["_id"]:
        raise AppError(422, "SAME_SOURCE", "Choose two different documents or versions")
    title = f"{left[0]['title']} v{left[1]['revisionNo']} vs {right[0]['title']} v{right[1]['revisionNo']}"
    return envelope(request, service.create(db, ctx, "comparison", [left, right], {"focus": body.focus}, body.requestId, title))


@router.post("/extract", status_code=202)
def extract(body: ExtractIn, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    doc, rev = service.resolve_source(db, ctx, body.documentId, body.revisionId)
    title = f"{service.PRESET_TITLES[body.preset]} from {doc['title']} (v{rev['revisionNo']})"
    return envelope(request, service.create(db, ctx, "extraction", [(doc, rev)], {"preset": body.preset}, body.requestId, title))


@router.get("/artifacts")
def list_artifacts(request: Request, type: Literal["summary", "comparison", "extraction"] | None = None,
                   ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.list_artifacts(db, ctx, type))


@router.get("/artifacts/{artifactId}")
def get_artifact(artifactId: str, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.get(db, ctx, artifactId))


@router.get("/artifacts/{artifactId}/export")
def export_artifact(artifactId: str, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    filename, media_type, body = service.export(db, ctx, artifactId)
    return Response(body, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


@router.delete("/artifacts/{artifactId}", status_code=204)
def archive_artifact(artifactId: str, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    service.archive(db, ctx, artifactId)
    return Response(status_code=204)


@router.get("/usage")
def usage(request: Request, ctx: WorkspaceContext = Depends(OWNER), db: Database = Depends(get_db)):
    return envelope(request, service.usage(db, ctx))
