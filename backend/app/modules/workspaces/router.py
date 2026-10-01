from fastapi import APIRouter, Depends, Query, Request, Response
from pymongo.database import Database

from app.core.dependencies import MEMBER, OWNER, WorkspaceContext, get_current_user
from app.database.connection import get_db
from app.modules.audit.service import list_activity
from app.modules.workspaces import service
from app.modules.workspaces.schemas import (
    InvitationAccept,
    InvitationCreate,
    MemberUpdate,
    WorkspaceCreate,
    WorkspaceUpdate,
)
from app.shared.responses import envelope
from app.shared.utils import parse_oid

router = APIRouter(tags=["workspaces"])
W = "/workspaces/{workspaceId}"


@router.get("/workspaces")
def list_workspaces(request: Request, user: dict = Depends(get_current_user), db: Database = Depends(get_db)):
    items = service.list_for_user(db, user["_id"])
    return envelope(request, items, {"page": 1, "limit": len(items), "total": len(items)})


@router.post("/workspaces", status_code=201)
def create_workspace(
    body: WorkspaceCreate,
    request: Request,
    user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    return envelope(request, service.create(db, user["_id"], body))


@router.get(W)
def get_workspace(request: Request, ctx: WorkspaceContext = Depends(MEMBER)):
    return envelope(request, service.view(ctx.workspace, ctx.role))


@router.patch(W)
def update_workspace(
    body: WorkspaceUpdate,
    request: Request,
    ctx: WorkspaceContext = Depends(OWNER),
    db: Database = Depends(get_db),
):
    return envelope(request, service.update(db, ctx, body))


@router.get(W + "/members")
def list_members(request: Request, ctx: WorkspaceContext = Depends(OWNER), db: Database = Depends(get_db)):
    return envelope(request, service.list_members(db, ctx))


@router.post(W + "/invitations", status_code=201)
def create_invitation(
    body: InvitationCreate,
    request: Request,
    ctx: WorkspaceContext = Depends(OWNER),
    db: Database = Depends(get_db),
):
    return envelope(request, service.invite(db, ctx, body))


@router.post("/invitations/accept")
def accept_invitation(
    body: InvitationAccept,
    request: Request,
    user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    return envelope(request, service.accept_invitation(db, user, body))


@router.patch(W + "/members/{userId}", status_code=204)
def update_member(
    userId: str,
    body: MemberUpdate,
    ctx: WorkspaceContext = Depends(OWNER),
    db: Database = Depends(get_db),
):
    service.change_member_role(db, ctx, parse_oid(userId, "Member"), body.role)
    return Response(status_code=204)


@router.delete(W + "/members/{userId}", status_code=204)
def delete_member(userId: str, ctx: WorkspaceContext = Depends(OWNER), db: Database = Depends(get_db)):
    service.remove_member(db, ctx, parse_oid(userId, "Member"))
    return Response(status_code=204)


@router.get(W + "/activity")
def activity(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    ctx: WorkspaceContext = Depends(MEMBER),
    db: Database = Depends(get_db),
):
    # Owners see every event; other members see only their own actions.
    actor = None if ctx.role == "owner" else ctx.user_id
    return envelope(request, list_activity(db, ctx.workspace_id, actor, limit))
