from fastapi import APIRouter, Depends, Request, Response
from pymongo.database import Database

from app.core.dependencies import MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.modules.conversations import service
from app.modules.conversations.schemas import ConversationCreate
from app.shared.responses import envelope

router = APIRouter(prefix="/workspaces/{workspaceId}/conversations", tags=["conversations"])


@router.get("")
def list_conversations(request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    return envelope(request, service.list_conversations(db, ctx))


@router.post("", status_code=201)
def create_conversation(body: ConversationCreate, request: Request, ctx: WorkspaceContext = Depends(MEMBER),
                        db: Database = Depends(get_db)):
    return envelope(request, service.create(db, ctx, body))


@router.get("/{conversationId}/messages")
def list_messages(conversationId: str, request: Request, ctx: WorkspaceContext = Depends(MEMBER),
                  db: Database = Depends(get_db)):
    conv = service.get_own(db, ctx, conversationId)
    return envelope(request, service.visible_messages(db, ctx, conv))


@router.delete("/{conversationId}", status_code=204)
def archive_conversation(conversationId: str, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    service.archive(db, ctx, conversationId)
    return Response(status_code=204)
