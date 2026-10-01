from dataclasses import dataclass

from bson import ObjectId
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.core.exceptions import forbidden, not_found, unauthorized
from app.core.security import decode_access_token
from app.database.connection import get_db
from app.shared.utils import parse_oid

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Database = Depends(get_db),
) -> dict:
    if creds is None:
        raise unauthorized()
    payload = decode_access_token(creds.credentials)
    user = db.users.find_one({"_id": ObjectId(payload["sub"]), "status": "active"})
    if not user or user.get("tokenVersion", 0) != payload.get("ver"):
        raise unauthorized("Invalid or expired token")
    session = db.sessions.find_one({"_id": ObjectId(payload["sid"]), "revokedAt": None})
    if not session:
        raise unauthorized("Session has ended")
    return user


@dataclass
class WorkspaceContext:
    workspace: dict
    user: dict
    role: str

    @property
    def workspace_id(self) -> ObjectId:
        return self.workspace["_id"]

    @property
    def user_id(self) -> ObjectId:
        return self.user["_id"]


def get_workspace_context(
    workspaceId: str,
    user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> WorkspaceContext:
    # Non-members get 404, never 403, so workspace existence is not disclosed.
    ws = db.workspaces.find_one({"_id": parse_oid(workspaceId, "Workspace"), "members.userId": user["_id"]})
    if not ws:
        raise not_found("Workspace not found")
    role = next(m["role"] for m in ws["members"] if m["userId"] == user["_id"])
    return WorkspaceContext(workspace=ws, user=user, role=role)


def require_role(*roles: str):
    def _dependency(ctx: WorkspaceContext = Depends(get_workspace_context)) -> WorkspaceContext:
        if ctx.role not in roles:
            raise forbidden()
        return ctx

    return _dependency


OWNER = require_role("owner")
EDITOR = require_role("owner", "editor")
MEMBER = require_role("owner", "editor", "viewer")
