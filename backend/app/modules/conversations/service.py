from bson import ObjectId
from pymongo.database import Database

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import not_found
from app.modules.conversations.schemas import ConversationCreate
from app.modules.permissions.service import readable_filter
from app.shared.utils import parse_oid, utcnow

REDACTED = "This message is hidden because one of its sources is no longer available to you."


def view(conv: dict) -> dict:
    return {k: conv.get(k) for k in ("_id", "title", "scope", "createdAt", "updatedAt")}


def list_conversations(db: Database, ctx: WorkspaceContext) -> list[dict]:
    rows = db.conversations.find({"workspaceId": ctx.workspace_id, "userId": ctx.user_id, "archivedAt": None})
    return [view(c) for c in rows.sort([("updatedAt", -1), ("_id", -1)]).limit(100)]


def create(db: Database, ctx: WorkspaceContext, data: ConversationCreate) -> dict:
    scope: dict = {}
    if data.scope.documentIds:
        ids = list(dict.fromkeys(parse_oid(i, "Document") for i in data.scope.documentIds))
        readable = db.documents.count_documents({**readable_filter(ctx), "_id": {"$in": ids}})
        if readable != len(ids):
            raise not_found("Document not found")
        scope["documentIds"] = ids
    if data.scope.collectionId:
        cid = parse_oid(data.scope.collectionId, "Collection")
        if not db.collections.find_one({"_id": cid, "workspaceId": ctx.workspace_id, "archivedAt": None}):
            raise not_found("Collection not found")
        scope["collectionId"] = cid
    now = utcnow()
    conv = {
        "workspaceId": ctx.workspace_id,
        "userId": ctx.user_id,
        "title": (data.title or "New conversation").strip() or "New conversation",
        "scope": scope,
        "archivedAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    conv["_id"] = db.conversations.insert_one(conv).inserted_id
    return view(conv)


def get_own(db: Database, ctx: WorkspaceContext, conversation_id: str | ObjectId) -> dict:
    cid = conversation_id if isinstance(conversation_id, ObjectId) else parse_oid(conversation_id, "Conversation")
    conv = db.conversations.find_one(
        {"_id": cid, "workspaceId": ctx.workspace_id, "userId": ctx.user_id, "archivedAt": None}
    )
    if not conv:
        raise not_found("Conversation not found")  # conversations are private to their creator
    return conv


def archive(db: Database, ctx: WorkspaceContext, conversation_id: str) -> None:
    conv = get_own(db, ctx, conversation_id)
    db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"archivedAt": utcnow(), "updatedAt": utcnow()}})


def visible_messages(db: Database, ctx: WorkspaceContext, conv: dict, limit: int = 100) -> list[dict]:
    """History with any message redacted whose cited documents the caller can no longer read."""
    rows = list(db.messages.find({"conversationId": conv["_id"]}).sort([("createdAt", 1), ("_id", 1)]).limit(limit))
    cited = {c["documentId"] for m in rows for c in m.get("citations", [])}
    readable = {d["_id"] for d in db.documents.find({**readable_filter(ctx), "_id": {"$in": list(cited)}}, {"_id": 1})}
    out = []
    for m in rows:
        hidden = any(c["documentId"] not in readable for c in m.get("citations", []))
        out.append({
            "_id": m["_id"],
            "role": m["role"],
            "text": REDACTED if hidden else m["text"],
            "citations": [] if hidden else m.get("citations", []),
            "status": m.get("status", "complete"),
            "redacted": hidden,
            "insufficientEvidence": m.get("insufficientEvidence", False),
            "retrievalMode": m.get("retrievalMode"),
            "createdAt": m["createdAt"],
        })
    return out
