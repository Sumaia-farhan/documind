from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from app.ai.agents.assistant import ChatIn, chat
from app.core.dependencies import MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.shared.responses import envelope

router = APIRouter(prefix="/workspaces/{workspaceId}/ai", tags=["ai"])


@router.post("/chat")
def ai_chat(body: ChatIn, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    # Viewers may use the assistant too: it is read-only and private to the caller.
    return envelope(request, chat(db, ctx, body))
