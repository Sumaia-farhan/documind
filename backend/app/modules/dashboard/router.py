from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from app.core.dependencies import MEMBER, WorkspaceContext
from app.database.connection import get_db
from app.modules.audit.service import list_activity
from app.modules.documents.service import document_view
from app.modules.permissions.service import readable_filter
from app.shared.responses import envelope

router = APIRouter(prefix="/workspaces/{workspaceId}/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    # Every number here is computed over documents the caller can read, nothing else.
    query = readable_filter(ctx)
    by_status = {row["_id"]: row["n"] for row in db.documents.aggregate(
        [{"$match": query}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}]
    )}
    recent = db.documents.find(query).sort([("createdAt", -1), ("_id", -1)]).limit(5)
    actor = None if ctx.role == "owner" else ctx.user_id
    return envelope(request, {
        "documentCount": sum(by_status.values()),
        "statusCounts": by_status,
        "recentDocuments": [document_view(ctx, d) for d in recent],
        "recentActivity": list_activity(db, ctx.workspace_id, actor, 10),
    })
