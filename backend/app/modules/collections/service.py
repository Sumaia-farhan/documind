from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import AppError, conflict, not_found
from app.modules.audit.service import record
from app.modules.collections.schemas import CollectionCreate, CollectionUpdate
from app.modules.permissions.service import readable_filter
from app.shared.utils import name_key, parse_oid, utcnow

MAX_DOCUMENTS = 100
DUPLICATE = ("COLLECTION_EXISTS", "A collection with this name already exists")


def _readable_ids(db: Database, ctx: WorkspaceContext, ids: list[ObjectId]) -> set[ObjectId]:
    if not ids:
        return set()
    return {d["_id"] for d in db.documents.find({**readable_filter(ctx), "_id": {"$in": ids}}, {"_id": 1})}


def view(db: Database, ctx: WorkspaceContext, coll: dict) -> dict:
    # Only documents the caller can read are listed or counted.
    readable = _readable_ids(db, ctx, coll["documentIds"])
    visible = [i for i in coll["documentIds"] if i in readable]
    return {
        "_id": coll["_id"],
        "name": coll["name"],
        "createdBy": coll["createdBy"],
        "documentIds": visible,
        "documentCount": len(visible),
        "createdAt": coll["createdAt"],
        "updatedAt": coll["updatedAt"],
    }


def _get_active(db: Database, ctx: WorkspaceContext, collection_id: str) -> dict:
    coll = db.collections.find_one(
        {"_id": parse_oid(collection_id, "Collection"), "workspaceId": ctx.workspace_id, "archivedAt": None}
    )
    if not coll:
        raise not_found("Collection not found")
    return coll


def list_collections(db: Database, ctx: WorkspaceContext) -> list[dict]:
    colls = db.collections.find({"workspaceId": ctx.workspace_id, "archivedAt": None}).sort("nameKey", 1)
    return [view(db, ctx, c) for c in colls]


def create(db: Database, ctx: WorkspaceContext, data: CollectionCreate) -> dict:
    now = utcnow()
    name = " ".join(data.name.split())
    doc = {
        "workspaceId": ctx.workspace_id,
        "name": name,
        "nameKey": name_key(name),
        "createdBy": ctx.user_id,
        "documentIds": [],
        "archivedAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        doc["_id"] = db.collections.insert_one(doc).inserted_id
    except DuplicateKeyError:
        raise conflict(*DUPLICATE) from None
    record(db, ctx.workspace_id, ctx.user_id, "collection.created", "collection", doc["_id"])
    return view(db, ctx, doc)


def update(db: Database, ctx: WorkspaceContext, collection_id: str, data: CollectionUpdate) -> dict:
    coll = _get_active(db, ctx, collection_id)
    changes: dict = {}
    if data.name is not None:
        changes["name"] = " ".join(data.name.split())
        changes["nameKey"] = name_key(changes["name"])

    if data.addDocumentIds or data.removeDocumentIds:
        to_add = list(dict.fromkeys(parse_oid(i, "Document") for i in data.addDocumentIds))
        if len(_readable_ids(db, ctx, to_add)) != len(to_add):
            raise not_found("Document not found")
        to_remove = {parse_oid(i, "Document") for i in data.removeDocumentIds}
        ids = [i for i in coll["documentIds"] if i not in to_remove]
        ids += [i for i in to_add if i not in ids]
        if len(ids) > MAX_DOCUMENTS:
            raise AppError(422, "COLLECTION_FULL", f"A collection can hold at most {MAX_DOCUMENTS} documents")
        changes["documentIds"] = ids

    if changes:
        changes["updatedAt"] = utcnow()
        try:
            db.collections.update_one({"_id": coll["_id"]}, {"$set": changes})
        except DuplicateKeyError:
            raise conflict(*DUPLICATE) from None
        record(db, ctx.workspace_id, ctx.user_id, "collection.updated", "collection", coll["_id"])
    return view(db, ctx, {**coll, **changes})


def archive(db: Database, ctx: WorkspaceContext, collection_id: str) -> None:
    coll = _get_active(db, ctx, collection_id)
    now = utcnow()
    db.collections.update_one(
        {"_id": coll["_id"], "archivedAt": None},
        {"$set": {"archivedAt": now, "updatedAt": now, "nameKey": f"{coll['nameKey']}#archived#{coll['_id']}"}},
    )
    record(db, ctx.workspace_id, ctx.user_id, "collection.archived", "collection", coll["_id"])
