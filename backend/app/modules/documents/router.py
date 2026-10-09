from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pymongo.database import Database

from app.core.dependencies import EDITOR, MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.modules.documents import service
from app.modules.documents.schemas import DocumentUpdate, PermissionsUpdate
from app.shared.responses import envelope

router = APIRouter(prefix="/workspaces/{workspaceId}/documents", tags=["documents"])

IdempotencyKey = Header(alias="Idempotency-Key", min_length=8, max_length=100)


@router.get("")
def list_documents(
    request: Request,
    folderId: str | None = None,
    collectionId: str | None = None,
    type: Literal["pdf", "docx", "txt"] | None = None,
    status: Literal["uploaded", "parsing", "indexing", "ready", "failed"] | None = None,
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    ctx: WorkspaceContext = Depends(MEMBER),
    db: Database = Depends(get_db),
):
    items, meta = service.list_documents(
        db, ctx, folder_id=folderId, collection_id=collectionId, file_type=type, status=status, q=q,
        page=page, limit=limit,
    )
    return envelope(request, items, meta)


@router.post("", status_code=202)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None, max_length=200),
    folderId: str | None = Form(default=None),
    visibility: Literal["workspace", "restricted"] = Form(default="workspace"),
    idempotency_key: str = IdempotencyKey,
    ctx: WorkspaceContext = Depends(EDITOR),
    db: Database = Depends(get_db),
):
    result = service.upload(db, ctx, file.file, file.filename, title, folderId, visibility, idempotency_key)
    return envelope(request, result)


@router.get("/{documentId}")
def get_document(documentId: str, request: Request, ctx: WorkspaceContext = Depends(MEMBER),
                 db: Database = Depends(get_db)):
    return envelope(request, service.get_document(db, ctx, documentId))


@router.patch("/{documentId}")
def update_document(documentId: str, body: DocumentUpdate, request: Request,
                    ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.update_document(db, ctx, documentId, body))


@router.delete("/{documentId}", status_code=204)
def archive_document(documentId: str, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    service.archive_document(db, ctx, documentId)
    return Response(status_code=204)


@router.get("/{documentId}/revisions")
def list_revisions(documentId: str, request: Request, ctx: WorkspaceContext = Depends(MEMBER),
                   db: Database = Depends(get_db)):
    return envelope(request, service.list_revisions(db, ctx, documentId))


@router.post("/{documentId}/revisions", status_code=202)
def add_revision(
    documentId: str,
    request: Request,
    file: UploadFile = File(...),
    idempotency_key: str = IdempotencyKey,
    ctx: WorkspaceContext = Depends(EDITOR),
    db: Database = Depends(get_db),
):
    return envelope(request, service.add_revision(db, ctx, documentId, file.file, file.filename, idempotency_key))


@router.get("/{documentId}/revisions/{revisionId}/file")
def download_revision(documentId: str, revisionId: str, ctx: WorkspaceContext = Depends(MEMBER),
                      db: Database = Depends(get_db)):
    rev, path = service.get_revision_file(db, ctx, documentId, revisionId)
    # PDFs open inline for the viewer (range requests supported); other types always download.
    return FileResponse(
        path,
        media_type=rev["mimeType"],
        filename=rev["originalName"],
        content_disposition_type="inline" if rev["mimeType"] == "application/pdf" else "attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.get("/{documentId}/permissions")
def get_permissions(documentId: str, request: Request, ctx: WorkspaceContext = Depends(MEMBER),
                    db: Database = Depends(get_db)):
    return envelope(request, service.get_permissions(db, ctx, documentId))


@router.put("/{documentId}/permissions")
def set_permissions(documentId: str, body: PermissionsUpdate, request: Request,
                    ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.set_permissions(db, ctx, documentId, body))


@router.post("/{documentId}/revisions/{revisionId}/retry", status_code=202)
def retry_revision(documentId: str, revisionId: str, request: Request, ctx: WorkspaceContext = Depends(EDITOR),
                   db: Database = Depends(get_db)):
    return envelope(request, service.retry_revision(db, ctx, documentId, revisionId))


@router.get("/{documentId}/revisions/{revisionId}/chunks")
def list_chunks(
    documentId: str,
    revisionId: str,
    request: Request,
    ordinalStart: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    ctx: WorkspaceContext = Depends(MEMBER),
    db: Database = Depends(get_db),
):
    items, meta = service.list_chunks(db, ctx, documentId, revisionId, ordinalStart, limit)
    return envelope(request, items, meta)
