from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from app.core.dependencies import MEMBER, WorkspaceContext
from app.core.exceptions import not_found
from app.database.connection import get_db
from app.modules.permissions.service import readable_filter
from app.shared.responses import envelope
from app.shared.utils import parse_oid

router = APIRouter(prefix="/workspaces/{workspaceId}/jobs", tags=["jobs"])


@router.get("/{jobId}")
def get_job(jobId: str, request: Request, ctx: WorkspaceContext = Depends(MEMBER), db: Database = Depends(get_db)):
    job = db.jobs.find_one({"_id": parse_oid(jobId, "Job"), "workspaceId": ctx.workspace_id})
    doc_id = (job or {}).get("payload", {}).get("documentId")
    if not job or not db.documents.find_one({"_id": doc_id, **readable_filter(ctx)}, {"_id": 1}):
        raise not_found("Job not found")
    return envelope(request, {k: job.get(k) for k in ("_id", "type", "state", "attempts", "errorCode",
                                                       "createdAt", "updatedAt")})
