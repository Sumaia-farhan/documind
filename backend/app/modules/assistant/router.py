from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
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


class ResearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversationId: str
    question: str = Field(min_length=1, max_length=4000)
    requestId: str = Field(min_length=1, max_length=100)


@router.post("/research")
def ai_research(body: ResearchIn, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    """Multi-document question: sub-questions, bounded tool loop, synthesis with citations. No web access."""
    chat_body = ChatIn(conversationId=body.conversationId, message=body.question, requestId=body.requestId)
    return envelope(request, chat(db, ctx, chat_body, agent="research"))
