from fastapi import APIRouter, Depends, Request, Response
from pymongo.database import Database

from app.core.dependencies import EDITOR, MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.modules.collections import service
from app.modules.collections.schemas import CollectionCreate, CollectionUpdate
from app.shared.responses import envelope

router = APIRouter(prefix="/workspaces/{workspaceId}/collections", tags=["collections"])


@router.get("")
def list_collections(request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.list_collections(db, ctx))


@router.post("", status_code=201)
def create_collection(body: CollectionCreate, request: Request, ctx: WorkspaceContext = Depends(EDITOR),
                      db: Database = Depends(get_db)):
    return envelope(request, service.create(db, ctx, body))


@router.patch("/{collectionId}")
def update_collection(collectionId: str, body: CollectionUpdate, request: Request,
                      ctx: WorkspaceContext = Depends(EDITOR), db: Database = Depends(get_db)):
    return envelope(request, service.update(db, ctx, collectionId, body))


@router.delete("/{collectionId}", status_code=204)
def archive_collection(collectionId: str, ctx: WorkspaceContext = Depends(EDITOR), db: Database = Depends(get_db)):
    service.archive(db, ctx, collectionId)
    return Response(status_code=204)
