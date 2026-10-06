"""Document access rules. Folder or collection membership never widens access."""

from pymongo.database import Database

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import not_found
from app.shared.utils import parse_oid


def readable_filter(ctx: WorkspaceContext) -> dict:
    base = {"workspaceId": ctx.workspace_id, "archivedAt": None}
    if ctx.role == "owner":
        return base
    uid = ctx.user_id
    return {**base, "$or": [{"visibility": "workspace"}, {"createdBy": uid}, {"grants.userId": uid}]}


def can_read(ctx: WorkspaceContext, doc: dict) -> bool:
    if doc["workspaceId"] != ctx.workspace_id or doc.get("archivedAt"):
        return False
    if ctx.role == "owner" or doc["visibility"] == "workspace" or doc["createdBy"] == ctx.user_id:
        return True
    return any(g["userId"] == ctx.user_id for g in doc.get("grants", []))


def can_edit(ctx: WorkspaceContext, doc: dict) -> bool:
    if not can_read(ctx, doc) or ctx.role == "viewer":
        return False
    if ctx.role == "owner" or doc["createdBy"] == ctx.user_id:
        return True
    return any(g["userId"] == ctx.user_id and g["permission"] == "edit" for g in doc.get("grants", []))


def can_manage_permissions(ctx: WorkspaceContext, doc: dict) -> bool:
    if not can_read(ctx, doc):
        return False
    return ctx.role == "owner" or (ctx.role == "editor" and doc["createdBy"] == ctx.user_id)


def get_readable_document(db: Database, ctx: WorkspaceContext, document_id: str) -> dict:
    doc = db.documents.find_one({"_id": parse_oid(document_id, "Document"), **readable_filter(ctx)})
    if not doc:
        raise not_found("Document not found")
    return doc
