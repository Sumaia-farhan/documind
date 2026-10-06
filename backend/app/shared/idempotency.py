from datetime import timedelta

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import conflict
from app.shared.utils import utcnow

TTL = timedelta(days=1)


def _key(ctx: WorkspaceContext, operation: str, key: str) -> dict:
    return {"workspaceId": ctx.workspace_id, "userId": ctx.user_id, "operation": operation, "key": key}


def lookup(db: Database, ctx: WorkspaceContext, operation: str, key: str, request_hash: str) -> ObjectId | None:
    """Return the resource a previous identical request created, or None if this key is new."""
    rec = db.idempotency_keys.find_one(_key(ctx, operation, key))
    if not rec:
        return None
    if rec["requestHash"] != request_hash:
        raise conflict("IDEMPOTENCY_KEY_REUSED", "This Idempotency-Key was already used for a different request")
    return rec.get("resourceId")


def save(db: Database, ctx: WorkspaceContext, operation: str, key: str, request_hash: str, resource_id: ObjectId) -> None:
    now = utcnow()
    try:
        db.idempotency_keys.insert_one(
            {**_key(ctx, operation, key), "requestHash": request_hash, "resourceId": resource_id,
             "expiresAt": now + TTL, "createdAt": now}
        )
    except DuplicateKeyError:
        pass
