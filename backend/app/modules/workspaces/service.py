from datetime import timedelta

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.dependencies import WorkspaceContext
from app.core.exceptions import conflict, not_found
from app.core.security import hash_token, new_opaque_token
from app.modules.audit.service import record
from app.modules.workspaces import repository as repo
from app.modules.workspaces.schemas import (
    InvitationAccept,
    InvitationCreate,
    WorkspaceCreate,
    WorkspaceUpdate,
)
from app.shared.utils import utcnow


def _role_of(ws: dict, user_id: ObjectId) -> str:
    return next(m["role"] for m in ws["members"] if m["userId"] == user_id)


def view(ws: dict, role: str) -> dict:
    return {
        "_id": ws["_id"],
        "name": ws["name"],
        "role": role,
        "aiEnabled": ws["aiEnabled"],
        "dailyAiLimit": ws["dailyAiLimit"],
        "memberCount": len(ws["members"]),
        "createdAt": ws["createdAt"],
    }


def list_for_user(db: Database, user_id: ObjectId) -> list[dict]:
    return [view(ws, _role_of(ws, user_id)) for ws in repo.list_for_member(db, user_id)]


def create(db: Database, user_id: ObjectId, data: WorkspaceCreate) -> dict:
    now = utcnow()
    ws = repo.insert(
        db,
        {
            "name": data.name.strip(),
            "ownerId": user_id,
            "members": [{"userId": user_id, "role": "owner"}],
            "aiEnabled": False,
            "dailyAiLimit": get_settings().ai_daily_request_limit,
            "schemaVersion": 1,
            "createdAt": now,
            "updatedAt": now,
        },
    )
    record(db, ws["_id"], user_id, "workspace.created", "workspace", ws["_id"])
    return view(ws, "owner")


def update(db: Database, ctx: WorkspaceContext, data: WorkspaceUpdate) -> dict:
    fields = data.model_dump(exclude_none=True)
    if "name" in fields:
        fields["name"] = fields["name"].strip()
    if fields:
        repo.update_fields(db, ctx.workspace_id, fields)
        record(db, ctx.workspace_id, ctx.user_id, "workspace.updated", "workspace", ctx.workspace_id,
               {"fields": sorted(fields)})
    return view({**ctx.workspace, **fields}, ctx.role)


def list_members(db: Database, ctx: WorkspaceContext) -> list[dict]:
    ids = [m["userId"] for m in ctx.workspace["members"]]
    users = {u["_id"]: u for u in db.users.find({"_id": {"$in": ids}}, {"email": 1, "fullName": 1})}
    return [
        {
            "userId": m["userId"],
            "role": m["role"],
            "email": users.get(m["userId"], {}).get("email"),
            "fullName": users.get(m["userId"], {}).get("fullName"),
        }
        for m in ctx.workspace["members"]
    ]


def invite(db: Database, ctx: WorkspaceContext, data: InvitationCreate) -> dict:
    email = data.email.strip().lower()
    member_ids = [m["userId"] for m in ctx.workspace["members"]]
    if db.users.find_one({"_id": {"$in": member_ids}, "email": email}):
        raise conflict("ALREADY_MEMBER", "This person is already a member")
    token = new_opaque_token()
    now = utcnow()
    doc = {
        "workspaceId": ctx.workspace_id,
        "email": email,
        "role": data.role,
        "tokenHash": hash_token(token),
        "expiresAt": now + timedelta(days=get_settings().invitation_days),
        "createdBy": ctx.user_id,
        "acceptedAt": None,
        "revokedAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        doc["_id"] = db.invitations.insert_one(doc).inserted_id
    except DuplicateKeyError:  # astronomically unlikely token collision
        raise conflict("RETRY", "Please try again") from None
    record(db, ctx.workspace_id, ctx.user_id, "invitation.created", "invitation", doc["_id"],
           {"role": data.role})
    # The raw token is returned once; only its hash is stored.
    return {"_id": doc["_id"], "email": email, "role": data.role, "expiresAt": doc["expiresAt"],
            "token": token}


def accept_invitation(db: Database, user: dict, data: InvitationAccept) -> dict:
    inv = db.invitations.find_one({"tokenHash": hash_token(data.token), "revokedAt": None})
    if not inv or inv["expiresAt"] <= utcnow() or inv["email"] != user["email"]:
        raise not_found("Invitation not found or expired")
    added = repo.add_member(db, inv["workspaceId"], user["_id"], inv["role"],
                            get_settings().max_workspace_members)
    ws = db.workspaces.find_one({"_id": inv["workspaceId"]})
    if not ws:
        raise not_found("Invitation not found or expired")
    if added.modified_count == 0 and not any(m["userId"] == user["_id"] for m in ws["members"]):
        raise conflict("MEMBER_LIMIT", "This workspace has reached its member limit")
    if added.modified_count:
        db.invitations.update_one({"_id": inv["_id"], "acceptedAt": None},
                                  {"$set": {"acceptedAt": utcnow(), "updatedAt": utcnow()}})
        record(db, ws["_id"], user["_id"], "member.joined", "user", user["_id"], {"role": inv["role"]})
    return view(ws, _role_of(ws, user["_id"]))


def change_member_role(db: Database, ctx: WorkspaceContext, user_id: ObjectId, role: str) -> None:
    if repo.set_member_role(db, ctx.workspace_id, user_id, role).matched_count == 0:
        raise not_found("Member not found")
    record(db, ctx.workspace_id, ctx.user_id, "member.role_changed", "user", user_id, {"role": role})


def remove_member(db: Database, ctx: WorkspaceContext, user_id: ObjectId) -> None:
    if repo.remove_member(db, ctx.workspace_id, user_id).modified_count == 0:
        raise not_found("Member not found")
    # Drop the removed member's document grants so they cannot revive on a later re-invite.
    db.documents.update_many({"workspaceId": ctx.workspace_id, "grants.userId": user_id},
                             {"$pull": {"grants": {"userId": user_id}}})
    record(db, ctx.workspace_id, ctx.user_id, "member.removed", "user", user_id)
