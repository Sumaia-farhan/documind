from bson import ObjectId
from pymongo.database import Database

from app.shared.utils import utcnow


def record(
    db: Database,
    workspace_id: ObjectId,
    actor_id: ObjectId,
    action: str,
    entity_type: str,
    entity_id: ObjectId,
    metadata: dict | None = None,
) -> None:
    db.audit_logs.insert_one(
        {
            "workspaceId": workspace_id,
            "actorId": actor_id,
            "action": action,
            "entityType": entity_type,
            "entityId": entity_id,
            "metadata": metadata or {},
            "createdAt": utcnow(),
        }
    )


def list_activity(db: Database, workspace_id: ObjectId, actor_id: ObjectId | None, limit: int) -> list[dict]:
    query: dict = {"workspaceId": workspace_id}
    if actor_id is not None:
        query["actorId"] = actor_id
    return list(db.audit_logs.find(query).sort([("createdAt", -1), ("_id", -1)]).limit(limit))
