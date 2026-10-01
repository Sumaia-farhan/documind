from fastapi import APIRouter, Depends, Request, Response
from pymongo.database import Database

from app.core.dependencies import EDITOR, MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.modules.folders import service
from app.modules.folders.schemas import FolderCreate, FolderUpdate
from app.shared.responses import envelope

router = APIRouter(prefix="/workspaces/{workspaceId}/folders", tags=["folders"])


@router.get("")
def list_folders(request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.list_folders(db, ctx))


@router.post("", status_code=201)
def create_folder(
    body: FolderCreate,
    request: Request,
    ctx: WorkspaceContext = Depends(EDITOR),
    db: Database = Depends(get_db),
):
    return envelope(request, service.create(db, ctx, body))


@router.patch("/{folderId}")
def update_folder(
    folderId: str,
    body: FolderUpdate,
    request: Request,
    ctx: WorkspaceContext = Depends(EDITOR),
    db: Database = Depends(get_db),
):
    return envelope(request, service.update(db, ctx, folderId, body))


@router.delete("/{folderId}", status_code=204)
def delete_folder(folderId: str, ctx: WorkspaceContext = Depends(EDITOR), db: Database = Depends(get_db)):
    service.archive(db, ctx, folderId)
    return Response(status_code=204)
