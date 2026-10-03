from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import AppError, conflict, not_found
from app.modules.audit.service import record
from app.modules.folders import repository as repo
from app.modules.folders.schemas import FolderCreate, FolderUpdate
from app.shared.utils import name_key, parse_oid, utcnow

MAX_DEPTH = 50
DUPLICATE = ("FOLDER_EXISTS", "A folder with this name already exists here")


def view(folder: dict) -> dict:
    return {k: folder.get(k) for k in ("_id", "name", "parentId", "createdBy", "createdAt", "updatedAt")}


def _resolve_parent(db: Database, ctx: WorkspaceContext, parent_id: str | None) -> ObjectId | None:
    if parent_id is None:
        return None
    parent = repo.get_active(db, ctx.workspace_id, parse_oid(parent_id, "Parent folder"))
    if not parent:
        raise not_found("Parent folder not found")
    return parent["_id"]


def list_folders(db: Database, ctx: WorkspaceContext) -> list[dict]:
    return [view(f) for f in repo.list_active(db, ctx.workspace_id)]


def create(db: Database, ctx: WorkspaceContext, data: FolderCreate) -> dict:
    now = utcnow()
    name = " ".join(data.name.split())
    doc = {
        "workspaceId": ctx.workspace_id,
        "parentId": _resolve_parent(db, ctx, data.parentId),
        "name": name,
        "nameKey": name_key(name),
        "createdBy": ctx.user_id,
        "archivedAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        doc["_id"] = db.folders.insert_one(doc).inserted_id
    except DuplicateKeyError:
        raise conflict(*DUPLICATE) from None
    record(db, ctx.workspace_id, ctx.user_id, "folder.created", "folder", doc["_id"])
    return view(doc)


def _assert_no_cycle(db: Database, ctx: WorkspaceContext, folder_id: ObjectId, new_parent: ObjectId) -> None:
    current: ObjectId | None = new_parent
    for _ in range(MAX_DEPTH):
        if current is None:
            return
        if current == folder_id:
            raise conflict("FOLDER_CYCLE", "A folder cannot be moved inside itself")
        node = repo.get_active(db, ctx.workspace_id, current)
        current = node["parentId"] if node else None
    raise AppError(422, "FOLDER_TOO_DEEP", f"Folders can be nested at most {MAX_DEPTH} levels")


def update(db: Database, ctx: WorkspaceContext, folder_id: str, data: FolderUpdate) -> dict:
    folder = repo.get_active(db, ctx.workspace_id, parse_oid(folder_id, "Folder"))
    if not folder:
        raise not_found("Folder not found")
    changes: dict = {}
    if data.name is not None:
        changes["name"] = " ".join(data.name.split())
        changes["nameKey"] = name_key(changes["name"])
    if "parentId" in data.model_fields_set:
        parent = _resolve_parent(db, ctx, data.parentId)
        if parent is not None:
            _assert_no_cycle(db, ctx, folder["_id"], parent)
        changes["parentId"] = parent
    if changes:
        changes["updatedAt"] = utcnow()
        try:
            db.folders.update_one({"_id": folder["_id"]}, {"$set": changes})
        except DuplicateKeyError:
            raise conflict(*DUPLICATE) from None
        record(db, ctx.workspace_id, ctx.user_id, "folder.updated", "folder", folder["_id"])
    return view({**folder, **changes})


def archive(db: Database, ctx: WorkspaceContext, folder_id: str) -> None:
    folder = repo.get_active(db, ctx.workspace_id, parse_oid(folder_id, "Folder"))
    if not folder:
        raise not_found("Folder not found")
    if repo.has_children(db, ctx.workspace_id, folder["_id"]):
        raise conflict("FOLDER_NOT_EMPTY", "Move or archive the folder's contents first")
    now = utcnow()
    # Suffix the key so the name can be reused while the unique index stays simple.
    db.folders.update_one(
        {"_id": folder["_id"], "archivedAt": None},
        {"$set": {"archivedAt": now, "updatedAt": now, "nameKey": f"{folder['nameKey']}#archived#{folder['_id']}"}},
    )
    record(db, ctx.workspace_id, ctx.user_id, "folder.archived", "folder", folder["_id"])
